/**
 * esp32_smart_banana_node.ino
 * SMART BANANA FARMING - ESP32 DUAL RELAY & 7-IN-1 SENSOR CONTROLLER
 * 
 * Hardware Architecture:
 * - ESP32 NodeMCU-32S
 * - SX1276 / RFM95W LoRa Transceiver (LoRaWAN Class C)
 * - 2-Channel Optocoupler Relay Module (GPIO 26, GPIO 27)
 * - 7-in-1 Modbus RS485 Soil NPK Sensor (Hardware Serial 2)
 * - Hardware Watchdog Timer + 30-min Safety Auto-Cutoff
 */

#include <Arduino.h>
#include <esp_task_wdt.h>

// ==========================================
// PIN DEFINITIONS
// ==========================================
#define RELAY_1_PIN          26  // Irrigation Pump (Active HIGH)
#define RELAY_2_PIN          27  // Secondary Water Pump (Active HIGH)
#define RELAY_1_FEEDBACK_PIN 34  // Auxiliary contact feedback
#define RELAY_2_FEEDBACK_PIN 35  // Auxiliary contact feedback
#define EMERGENCY_STOP_PIN   32  // Hardware Emergency Stop (Active LOW)

#define RS485_RX_PIN         16
#define RS485_TX_PIN         17
#define RS485_DE_RE_PIN      4

// Safety Configuration
#define WDT_TIMEOUT_SECONDS     10
#define MAX_RUNTIME_MS          (30UL * 60UL * 1000UL) // 30 mins

// Relay State Variables
bool relay1_state = false;
bool relay2_state = false;
unsigned long relay1_start_time = 0;
unsigned long relay2_start_time = 0;
volatile bool emergency_stop_triggered = false;

// Hardware Interrupt for Emergency Stop
void IRAM_ATTR handleEmergencyStop() {
    emergency_stop_triggered = true;
    digitalWrite(RELAY_1_PIN, LOW);
    digitalWrite(RELAY_2_PIN, LOW);
}

void setup() {
    Serial.begin(115200);

    // 1. FAIL-SAFE INITIALIZATION: Both relays start OFF
    pinMode(RELAY_1_PIN, OUTPUT);
    pinMode(RELAY_2_PIN, OUTPUT);
    digitalWrite(RELAY_1_PIN, LOW);
    digitalWrite(RELAY_2_PIN, LOW);

    // Contact feedback inputs
    pinMode(RELAY_1_FEEDBACK_PIN, INPUT_PULLUP);
    pinMode(RELAY_2_FEEDBACK_PIN, INPUT_PULLUP);

    // Hardware Emergency Stop interrupt
    pinMode(EMERGENCY_STOP_PIN, INPUT_PULLUP);
    attachInterrupt(digitalPinToInterrupt(EMERGENCY_STOP_PIN), handleEmergencyStop, FALLING);

    // 2. Hardware Watchdog Timer
    esp_task_wdt_init(WDT_TIMEOUT_SECONDS, true);
    esp_task_wdt_add(NULL);

    Serial.println("[BOOT] Smart Banana Node Initialized. Relays are OFF.");
}

void processDownlinkCommand(uint8_t relayMask, uint16_t commandId) {
    if (emergency_stop_triggered) {
        Serial.println("[SAFETY] Emergency Stop Active. Commands rejected.");
        return;
    }

    // Bit 0: Relay 1
    bool target1 = (relayMask & 0x01) != 0;
    // Bit 1: Relay 2
    bool target2 = (relayMask & 0x02) != 0;
    // Bit 7: Remote Emergency Stop
    bool remoteEStop = (relayMask & 0x80) != 0;

    if (remoteEStop) {
        handleEmergencyStop();
        return;
    }

    // Process Relay 1 Independently
    if (target1 != relay1_state) {
        relay1_state = target1;
        digitalWrite(RELAY_1_PIN, relay1_state ? HIGH : LOW);
        relay1_start_time = relay1_state ? millis() : 0;
        Serial.printf("[RELAY 1] Switched to %s (Cmd: %u)\n", relay1_state ? "ON" : "OFF", commandId);
    }

    // Process Relay 2 Independently
    if (target2 != relay2_state) {
        relay2_state = target2;
        digitalWrite(RELAY_2_PIN, relay2_state ? HIGH : LOW);
        relay2_start_time = relay2_state ? millis() : 0;
        Serial.printf("[RELAY 2] Switched to %s (Cmd: %u)\n", relay2_state ? "ON" : "OFF", commandId);
    }
}

void loop() {
    esp_task_wdt_reset();

    // Safety: Auto-cutoff if max runtime is exceeded
    unsigned long now = millis();
    if (relay1_state && (now - relay1_start_time >= MAX_RUNTIME_MS)) {
        relay1_state = false;
        digitalWrite(RELAY_1_PIN, LOW);
        Serial.println("[SAFETY CUT-OFF] Relay 1 exceeded 30 min maximum runtime. Automatically stopped.");
    }

    if (relay2_state && (now - relay2_start_time >= MAX_RUNTIME_MS)) {
        relay2_state = false;
        digitalWrite(RELAY_2_PIN, LOW);
        Serial.println("[SAFETY CUT-OFF] Relay 2 exceeded 30 min maximum runtime. Automatically stopped.");
    }

    delay(50);
}
