
/**
 * SMART BANANA FARMING
 * Firebase Realtime Database + Dual Motor Control
 * Sensor Monitoring + AI Prediction History
 */

import { initializeApp, getApps, getApp } from 'firebase/app';

import {
  getDatabase,
  ref,
  onValue,
  set,
  update,
  get,
  goOnline
} from 'firebase/database';

// =====================================================
// 1. FIREBASE CONFIGURATION
// =====================================================

const DATABASE_URL =
  import.meta.env.VITE_FIREBASE_DATABASE_URL ||
  'https://uzhavanai-ai-default-rtdb.asia-southeast1.firebasedatabase.app/';

const PROJECT_ID =
  import.meta.env.VITE_FIREBASE_PROJECT_ID ||
  'uzhavanai-ai-default';

const firebaseConfig = {
  projectId: PROJECT_ID,
  databaseURL: DATABASE_URL
};

export const BASE_PATH = 'smart_banana';

const MOTOR_COMMAND_PATH = `${BASE_PATH}/motor_control/commands`;
const MOTOR_STATUS_PATH = `${BASE_PATH}/motor_control/status`;

let app = null;
let db = null;
let firebaseInitialized = false;

try {
  app = getApps().length
    ? getApp()
    : initializeApp(firebaseConfig);

  db = getDatabase(app, DATABASE_URL);
  goOnline(db);

  firebaseInitialized = true;

  console.log('[FIREBASE] Initialized successfully');
  console.log('[MOTOR] Database URL:', DATABASE_URL);
  console.log('[MOTOR] Project ID:', PROJECT_ID);
} catch (error) {
  firebaseInitialized = false;

  console.error(
    '[FIREBASE] Initialization failed:',
    error
  );
}

// =====================================================
// 2. HELPERS
// =====================================================

function requireDatabase() {
  if (!firebaseInitialized || !db) {
    throw new Error(
      'Firebase Realtime Database is not initialized.'
    );
  }

  return db;
}

function createCommandId(relayId) {
  return (
    `CMD_${relayId}_${Date.now()}_` +
    Math.random().toString(36).slice(2, 8)
  );
}

function normalizeMotorStatus(value) {
  const source =
    value && typeof value === 'object'
      ? value
      : {};

  return {
    relay_1: source.relay_1 || null,
    relay_2: source.relay_2 || null
  };
}

// =====================================================
// 3. LATEST SENSOR READINGS
// =====================================================

export function subscribeToLatestReadings(callback) {
  if (!firebaseInitialized || !db) {
    console.error('[SENSOR] Firebase unavailable');
    callback(null);
    return () => {};
  }

  const latestRef = ref(
    db,
    `${BASE_PATH}/sensor_readings/latest`
  );

  return onValue(
    latestRef,
    (snapshot) => {
      const data = snapshot.val();

      if (data) {
        callback(data);
        return;
      }

      // Legacy database path support.
      get(ref(db, 'sensor_readings/latest'))
        .then((legacySnapshot) => {
          callback(legacySnapshot.val() || null);
        })
        .catch((error) => {
          console.error(
            '[SENSOR] Legacy reading error:',
            error
          );
          callback(null);
        });
    },
    (error) => {
      console.error(
        '[SENSOR] Latest readings error:',
        error
      );

      callback(null);
    }
  );
}

// =====================================================
// 4. SENSOR HISTORY
// =====================================================

export function subscribeToSensorHistory(callback) {
  if (!firebaseInitialized || !db) {
    callback([]);
    return () => {};
  }

  const historyRef = ref(
    db,
    `${BASE_PATH}/sensor_readings/history`
  );

  return onValue(
    historyRef,
    (snapshot) => {
      const data = snapshot.val();

      if (!data || typeof data !== 'object') {
        callback([]);
        return;
      }

      const records = Object.values(data)
        .filter(
          (item) => item && typeof item === 'object'
        )
        .sort(
          (a, b) =>
            new Date(a.timestamp || 0).getTime() -
            new Date(b.timestamp || 0).getTime()
        )
        .slice(-20)
        .map((item) => ({
          timestamp: item.timestamp
            ? new Date(item.timestamp).toLocaleTimeString(
                [],
                {
                  hour: '2-digit',
                  minute: '2-digit'
                }
              )
            : '--:--',

          Moisture: item.Moisture_Percentage,
          Temperature: item.Temperature_C,
          EC: item.EC_Value,
          pH: item.pH_Level,
          Nitrogen: item.Nitrogen_mg_kg,
          Phosphorus: item.Phosphorus_mg_kg,
          Potassium: item.Potassium_mg_kg
        }));

      callback(records);
    },
    (error) => {
      console.error(
        '[SENSOR] History subscription failed:',
        error
      );

      callback([]);
    }
  );
}

// =====================================================
// 5. AI PREDICTION HISTORY
// =====================================================

export function subscribeToPredictionHistory(callback) {
  if (!firebaseInitialized || !db) {
    callback([]);
    return () => {};
  }

  const historyRef = ref(
    db,
    `${BASE_PATH}/sensor_readings/history`
  );

  return onValue(
    historyRef,
    (snapshot) => {
      const data = snapshot.val();

      if (!data || typeof data !== 'object') {
        callback([]);
        return;
      }

      const records = Object.entries(data)
        .map(([key, item]) => {
          if (!item || typeof item !== 'object') {
            return null;
          }

          return {
            id: key,

            device_id:
              item.device_id || 'Unknown Device',

            prediction:
              item.predicted_issue ||
              item.prediction ||
              'Unknown',

            confidence: Number(
              item.model_probability ??
              item.confidence ??
              0
            ),

            soil_health_score: Number(
              item.soil_health_score ??
              item.soil_health?.score ??
              0
            ),

            soil_health_status:
              item.soil_health_status ||
              item.soil_health?.status ||
              'Unknown',

            recommendation:
              item.recommendation ||
              'No recommendation available',

            timestamp: item.timestamp || null,

            top_predictions:
              item.top_predictions || [],

            sensor_readings: {
              Moisture_Percentage:
                item.Moisture_Percentage,

              Temperature_C:
                item.Temperature_C,

              EC_Value:
                item.EC_Value,

              pH_Level:
                item.pH_Level,

              Nitrogen_mg_kg:
                item.Nitrogen_mg_kg,

              Phosphorus_mg_kg:
                item.Phosphorus_mg_kg,

              Potassium_mg_kg:
                item.Potassium_mg_kg
            }
          };
        })
        .filter(Boolean)
        .sort(
          (a, b) =>
            new Date(b.timestamp || 0).getTime() -
            new Date(a.timestamp || 0).getTime()
        )
        .slice(0, 100);

      callback(records);
    },
    (error) => {
      console.error(
        '[AI] Prediction history error:',
        error
      );

      callback([]);
    }
  );
}

// =====================================================
// 6. MOTOR STATUS SUBSCRIPTION
// =====================================================

export function subscribeToMotorStatus(callback) {
  if (!firebaseInitialized || !db) {
    console.error(
      '[MOTOR] Cannot subscribe: Firebase unavailable'
    );

    callback(normalizeMotorStatus(null));
    return () => {};
  }

  console.log(
    '[MOTOR] Subscribing to:',
    MOTOR_STATUS_PATH
  );

  const statusRef = ref(db, MOTOR_STATUS_PATH);

  return onValue(
    statusRef,
    (snapshot) => {
      const status = normalizeMotorStatus(
        snapshot.val()
      );

      console.log(
        '[MOTOR] Live status received:',
        status
      );

      callback(status);
    },
    (error) => {
      console.error(
        '[MOTOR] Status subscription failed:',
        error.code,
        error.message
      );

      // Do not display fake confirmed motor states.
      callback(normalizeMotorStatus(null));
    }
  );
}

// =====================================================
// 7. MOTOR COMMANDS SUBSCRIPTION (OPTIONAL)
// =====================================================

export function subscribeToMotorCommands(callback) {
  if (!firebaseInitialized || !db) {
    callback({});
    return () => {};
  }

  return onValue(
    ref(db, MOTOR_COMMAND_PATH),
    (snapshot) => {
      console.log(
        '[MOTOR] Commands received:',
        snapshot.val()
      );

      callback(snapshot.val() || {});
    },
    (error) => {
      console.error(
        '[MOTOR] Command subscription failed:',
        error
      );

      callback({});
    }
  );
}

// =====================================================
// 8. SEND MOTOR COMMAND
// =====================================================

export async function sendMotorCommand(
  relayId,
  desiredState
) {
  if (!['relay_1', 'relay_2'].includes(relayId)) {
    throw new Error(`Invalid relay: ${relayId}`);
  }

  const database = requireDatabase();

  const commandId = createCommandId(relayId);

  const path = `${MOTOR_COMMAND_PATH}/${relayId}`;

  const payload = {
    desired_state: Boolean(desiredState),
    command_id: commandId,
    updated_at: new Date().toISOString()
  };

  console.log(
    '[MOTOR] Database URL:',
    DATABASE_URL
  );

  console.log(
    '[MOTOR] Sending command:',
    {
      path,
      payload
    }
  );

  try {
    const commandRef = ref(database, path);

    // Writes command to Firebase Realtime Database.
    await set(commandRef, payload);

    console.log(
      '[MOTOR] Command write acknowledged by Firebase:',
      commandId
    );

    // Read back to verify the command is visible.
    const snapshot = await get(commandRef);
    const savedCommand = snapshot.val();

    console.log(
      '[MOTOR] Command readback:',
      savedCommand
    );

    if (
      savedCommand?.command_id !== commandId ||
      savedCommand?.desired_state !==
        Boolean(desiredState)
    ) {
      throw new Error(
        'Firebase command readback does not match the request.'
      );
    }

    console.log(
      '[MOTOR] Command verified:',
      relayId,
      desiredState ? 'ON' : 'OFF'
    );

    return {
      success: true,
      commandId,
      relayId,
      desiredState: Boolean(desiredState)
    };
  } catch (error) {
    console.error(
      '[MOTOR] Firebase write or verification failed:',
      {
        code: error.code,
        message: error.message,
        path
      }
    );

    throw error;
  }
}

// =====================================================
// 9. EMERGENCY STOP
// =====================================================

export async function sendEmergencyStop() {
  const database = requireDatabase();

  const commandId = `ESTOP_${Date.now()}`;
  const timestamp = new Date().toISOString();

  const updates = {
    [`${MOTOR_COMMAND_PATH}/emergency_stop`]: {
      active: true,
      command_id: commandId,
      timestamp
    },

    [`${MOTOR_COMMAND_PATH}/relay_1`]: {
      desired_state: false,
      command_id: `${commandId}_R1`,
      updated_at: timestamp
    },

    [`${MOTOR_COMMAND_PATH}/relay_2`]: {
      desired_state: false,
      command_id: `${commandId}_R2`,
      updated_at: timestamp
    }
  };

  console.log(
    '[MOTOR] Sending emergency stop:',
    updates
  );

  try {
    await update(ref(database), updates);

    console.log(
      '[MOTOR] Emergency stop acknowledged by Firebase'
    );

    return {
      success: true,
      commandId,
      timestamp
    };
  } catch (error) {
    console.error(
      '[MOTOR] Emergency stop failed:',
      error
    );

    throw error;
  }
}

// =====================================================
// 10. CONNECTION TEST
// =====================================================

export async function testMotorFirebaseConnection() {
  const database = requireDatabase();

  const testPath = `${BASE_PATH}/motor_control`;

  console.log(
    '[MOTOR] Testing Firebase connection...'
  );

  console.log(
    '[MOTOR] Database URL:',
    DATABASE_URL
  );

  try {
    const snapshot = await get(
      ref(database, testPath)
    );

    const data = snapshot.val();

    console.log(
      '[MOTOR] Firebase connection successful'
    );

    console.log(
      '[MOTOR] Motor control data:',
      data
    );

    return {
      connected: true,
      data
    };
  } catch (error) {
    console.error(
      '[MOTOR] Firebase connection test failed:',
      error
    );

    throw error;
  }
}

// =====================================================
// 11. EXPORT FIREBASE CONNECTION
// =====================================================

export { app, db, DATABASE_URL };



// =====================================================
// RESET EMERGENCY STOP
// =====================================================

export async function resetEmergencyStop() {
  const database = requireDatabase();

  const timestamp = new Date().toISOString();
  const commandId = `RESET_${Date.now()}`;

  const updates = {
    [`${MOTOR_COMMAND_PATH}/emergency_stop`]: {
      active: false,
      command_id: commandId,
      timestamp: timestamp
    },

    [`${MOTOR_COMMAND_PATH}/relay_1`]: {
      desired_state: false,
      command_id: `${commandId}_R1`,
      updated_at: timestamp
    },

    [`${MOTOR_COMMAND_PATH}/relay_2`]: {
      desired_state: false,
      command_id: `${commandId}_R2`,
      updated_at: timestamp
    }
  };

  try {
    await update(ref(database), updates);

    console.log("[MOTOR] Emergency stop reset successfully");

    return {
      success: true,
      commandId,
      timestamp
    };

  } catch (error) {
    console.error("[MOTOR] Emergency reset failed:", error);
    throw error;
  }
}


// =====================================================
// SUBSCRIBE TO EMERGENCY STOP STATUS
// =====================================================

export function subscribeToEmergencyStop(callback) {
  if (!firebaseInitialized || !db) {
    console.error("[MOTOR] Firebase unavailable");

    callback(true);
    return () => {};
  }

  const emergencyRef = ref(
    db,
    `${MOTOR_COMMAND_PATH}/emergency_stop`
  );

  return onValue(
    emergencyRef,

    (snapshot) => {
      const data = snapshot.val();
      const active = data?.active === true;

      console.log("[MOTOR] Emergency stop active:", active);

      callback(active);
    },

    (error) => {
      console.error(
        "[MOTOR] Emergency status subscription failed:",
        error
      );

      // Keep controls locked if status cannot be verified.
      callback(true);
    }
  );
}
