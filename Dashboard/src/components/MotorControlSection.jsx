
import React, { useCallback, useEffect, useRef, useState } from 'react';

import {
  Power,
  ShieldAlert,
  CheckCircle2,
  Clock,
  Loader2,
  Waves,
  Zap,
  AlertCircle,
  RotateCcw,
  Lock
} from 'lucide-react';

import ConfirmationModal from './ConfirmationModal';

import {
  sendMotorCommand,
  sendEmergencyStop,
  resetEmergencyStop,
  subscribeToEmergencyStop
} from '../firebase';

// =====================================================
// MOTOR CONFIGURATION
// =====================================================

const MOTORS = [
  {
    id: 'relay_1',
    name: 'Irrigation Pump',
    subtitle: 'Primary irrigation',
    number: '01',
    gpio: 'GPIO 26',
    accent: 'emerald'
  },
  {
    id: 'relay_2',
    name: 'Fertigation / Secondary Pump',
    subtitle: 'Fertigation & secondary line',
    number: '02',
    gpio: 'GPIO 27',
    accent: 'teal'
  }
];

// =====================================================
// DEFAULT CONFIRMATION MODAL
// =====================================================

const EMPTY_MODAL = {
  isOpen: false,
  title: '',
  message: '',
  confirmText: 'Confirm',
  confirmVariant: 'primary',
  metaInfo: '',
  action: null
};

// =====================================================
// HELPER FUNCTIONS
// =====================================================

function formatTime(value) {
  if (!value) return 'Not available';

  const date = new Date(value);

  return Number.isNaN(date.getTime())
    ? 'Not available'
    : date.toLocaleTimeString();
}

function confirmedState(status) {
  return (
    status?.confirmed === true &&
    (status?.state === 'ON' || status?.state === 'OFF')
  )
    ? status.state
    : null;
}

// =====================================================
// MAIN COMPONENT
// =====================================================

export default function MotorControlSection({
  motorStatus,
  onNotify
}) {

  const [pending, setPending] = useState({});
  const [emergencyPending, setEmergencyPending] = useState(false);
  const [emergencyActive, setEmergencyActive] = useState(true);
  const [emergencyKnown, setEmergencyKnown] = useState(false);
  const [resetLoading, setResetLoading] = useState(false);
  const [modal, setModal] = useState(EMPTY_MODAL);

  const pendingRef = useRef({});
  const timers = useRef({});
  const completedCommands = useRef(new Set());
  const latestStatusRef = useRef(motorStatus);
  const emergencyRef = useRef(true);
  const operationRef = useRef(false);
  const generationRef = useRef(0);

  useEffect(() => {
    latestStatusRef.current = motorStatus;
  }, [motorStatus]);

  const notify = useCallback((type, title, message) => {
    onNotify?.({ type, title, message });
  }, [onNotify]);

  // ===================================================
  // UPDATE PENDING REQUEST
  // ===================================================

  function updatePending(id, request) {
    pendingRef.current = {
      ...pendingRef.current,
      [id]: request
    };

    setPending({ ...pendingRef.current });
  }

  function clearPendingCommands() {
    generationRef.current += 1;

    Object.values(timers.current).forEach(clearTimeout);

    timers.current = {};
    pendingRef.current = {};

    setPending({});
  }

  // ===================================================
  // EMERGENCY STOP SUBSCRIPTION
  // ===================================================

  useEffect(() => {
    let unsubscribe;

    try {
      unsubscribe = subscribeToEmergencyStop((active) => {
        const locked = active !== false;

        emergencyRef.current = locked;

        setEmergencyActive(locked);
        setEmergencyKnown(true);

        if (locked) {
          clearPendingCommands();
        }

        console.log(
          '[MOTOR] Emergency stop active:',
          locked
        );
      });

    } catch (error) {
      console.error(
        '[MOTOR] Emergency subscription failed:',
        error
      );
      emergencyRef.current = true;
    }

    return () => {
      if (typeof unsubscribe === 'function') {
        unsubscribe();
      }
    };
  }, []);

  // ===================================================
  // MOTOR CONFIRMATION LISTENER
  // ===================================================

  useEffect(() => {
    for (const motor of MOTORS) {

      const request = pendingRef.current[motor.id];
      const status = motorStatus?.[motor.id];

      if (!request?.commandId || !status) continue;

      const expectedState =
        request.desiredState ? 'ON' : 'OFF';

      if (
        status.last_command_id === request.commandId &&
        status.confirmed === true &&
        status.state === expectedState
      ) {

        clearTimeout(timers.current[motor.id]);

        delete timers.current[motor.id];

        updatePending(motor.id, null);

        if (
          completedCommands.current.has(request.commandId)
        ) {
          continue;
        }

        completedCommands.current.add(request.commandId);

        notify(
          'success',
          `${motor.name} Confirmed`,
          `${motor.name} is now ${status.state}.`
        );
      }
    }
  }, [motorStatus, pending, notify]);

  // ===================================================
  // CLEANUP
  // ===================================================

  useEffect(() => {
    return () => {
      Object.values(timers.current).forEach(clearTimeout);
    };
  }, []);

  // ===================================================
  // EXECUTE MOTOR COMMAND
  // ===================================================

  async function executeMotorCommand(motor, desiredState) {

    setModal(EMPTY_MODAL);

    if (operationRef.current) return;

    if (desiredState && emergencyRef.current) {
      notify(
        'warning',
        'Emergency Stop Active',
        'Reset the emergency stop before starting a pump.'
      );

      return;
    }

    if (pendingRef.current[motor.id]) return;

    const generation = generationRef.current;

    updatePending(motor.id, {
      desiredState,
      commandId: null
    });

    try {

      const result = await sendMotorCommand(
        motor.id,
        desiredState
      );

      if (generation !== generationRef.current) return;

      if (!result?.commandId) {
        throw new Error(
          'Firebase did not return a command ID.'
        );
      }

      const commandId = result.commandId;

      updatePending(motor.id, {
        desiredState,
        commandId
      });

      clearTimeout(timers.current[motor.id]);

      timers.current[motor.id] = setTimeout(() => {

        const currentRequest =
          pendingRef.current[motor.id];

        if (
          currentRequest?.commandId !== commandId
        ) {
          return;
        }

        const latest =
          latestStatusRef.current?.[motor.id];

        const expectedState =
          desiredState ? 'ON' : 'OFF';

        if (
          latest?.last_command_id === commandId &&
          latest?.confirmed === true &&
          latest?.state === expectedState
        ) {

          updatePending(motor.id, null);

          if (
            !completedCommands.current.has(commandId)
          ) {

            completedCommands.current.add(commandId);

            notify(
              'success',
              `${motor.name} Confirmed`,
              `${motor.name} is now ${latest.state}.`
            );
          }

          return;
        }

        updatePending(motor.id, null);

        notify(
          'error',
          'Confirmation Timeout',
          `${motor.name} did not confirm the change. Please check its status.`
        );

      }, 15000);

    } catch (error) {

      if (generation !== generationRef.current) return;

      updatePending(motor.id, null);

      notify(
        'error',
        'Motor Command Failed',
        error?.message || 'Firebase write failed.'
      );
    }
  }

  // ===================================================
  // EXECUTE EMERGENCY STOP
  // ===================================================

  async function executeEmergencyStop() {

    setModal(EMPTY_MODAL);

    if (operationRef.current) return;

    operationRef.current = true;

    setEmergencyPending(true);

    emergencyRef.current = true;

    setEmergencyActive(true);

    clearPendingCommands();

    try {

      await sendEmergencyStop();

      notify(
        'warning',
        'Emergency Stop Sent',
        'Stopping both pumps. Waiting for confirmation.'
      );

    } catch (error) {

      notify(
        'error',
        'Emergency Stop Failed',
        error?.message || 'Firebase write failed.'
      );

      console.error(error);

    } finally {

      operationRef.current = false;

      setEmergencyPending(false);
    }
  }

  // ===================================================
  // EXECUTE EMERGENCY RESET
  // ===================================================

  async function executeEmergencyReset() {

    setModal(EMPTY_MODAL);

    if (operationRef.current) return;

    if (!emergencyRef.current) return;

    const latest = latestStatusRef.current;

    const bothStopped =
      confirmedState(latest?.relay_1) === 'OFF' &&
      confirmedState(latest?.relay_2) === 'OFF';

    if (!bothStopped) {

      notify(
        'warning',
        'Reset Not Available',
        'Wait until both pumps are confirmed OFF.'
      );

      return;
    }

    operationRef.current = true;

    setResetLoading(true);

    try {

      await resetEmergencyStop();

      clearPendingCommands();

      notify(
        'success',
        'Emergency Reset Sent',
        'Reset saved. Both pumps must remain OFF until manually started.'
      );

      // The Firebase subscription updates emergencyActive.

    } catch (error) {

      console.error(
        '[MOTOR] Emergency reset failed:',
        error
      );

      notify(
        'error',
        'Emergency Reset Failed',
        error?.message || 'Unable to reset emergency stop.'
      );

    } finally {

      operationRef.current = false;

      setResetLoading(false);
    }
  }

  // ===================================================
  // MOTOR CONFIRMATION MODAL
  // ===================================================

  function confirmMotor(motor, desiredState) {

    if (desiredState && emergencyRef.current) {

      notify(
        'warning',
        'Safety Lockout Active',
        'Reset Emergency Stop before starting the pump.'
      );

      return;
    }

    const action = desiredState ? 'ON' : 'OFF';

    setModal({
      isOpen: true,
      title: `Turn ${action} ${motor.name}?`,
      message:
        `Are you sure you want to turn ${action.toLowerCase()} the ${motor.name}?`,
      confirmText: `Turn ${action}`,
      confirmVariant: desiredState ? 'primary' : 'danger',
      metaInfo: '',
      action: () => executeMotorCommand(motor, desiredState)
    });
  }

  // ===================================================
  // EMERGENCY STOP CONFIRMATION
  // ===================================================

  function confirmEmergency() {

    setModal({
      isOpen: true,
      title: 'Emergency Stop — Both Pumps',
      message:
        'Are you sure you want to stop both pumps? This will activate the safety lockout.',
      confirmText: 'Emergency Stop',
      confirmVariant: 'danger',
      metaInfo:
        'Both pumps will remain locked until the emergency stop is reset.',
      action: executeEmergencyStop
    });
  }

  // ===================================================
  // EMERGENCY RESET CONFIRMATION
  // ===================================================

  function confirmResetEmergency() {

    setModal({
      isOpen: true,
      title: 'Reset Emergency Stop?',
      message:
        'Are you sure it is safe to release the emergency safety lockout?',
      confirmText: 'Reset Emergency Stop',
      confirmVariant: 'primary',
      metaInfo:
        'Both pumps will remain OFF. You must manually start each pump.',
      action: executeEmergencyReset
    });
  }

  // ===================================================
  // CURRENT MOTOR STATUS
  // ===================================================

  const state1 = confirmedState(motorStatus?.relay_1);
  const state2 = confirmedState(motorStatus?.relay_2);

  const bothOff =
    state1 === 'OFF' && state2 === 'OFF';

  const anyPending =
    Boolean(pending.relay_1 || pending.relay_2);

  const runningCount =
    Number(state1 === 'ON') +
    Number(state2 === 'ON');

const canEmergencyStop =
  !emergencyActive &&
  !emergencyPending &&
  !resetLoading;

  const canResetEmergency =
    emergencyKnown &&
    emergencyActive &&
    bothOff &&
    !emergencyPending &&
    !resetLoading &&
    !anyPending;

  // ===================================================
  // DASHBOARD UI
  // ===================================================

  return (

    <section
      id="motor-control-heading"
      className="space-y-6"
    >

      {/* Confirmation Modal */}

      <ConfirmationModal
        isOpen={modal.isOpen}
        title={modal.title}
        message={modal.message}
        confirmText={modal.confirmText}
        confirmVariant={modal.confirmVariant}
        metaInfo={modal.metaInfo}
        onConfirm={modal.action}
        onCancel={() => setModal(EMPTY_MODAL)}
      />

      {/* ============================================= */}
      {/* HEADER */}
      {/* ============================================= */}

      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">

        <div className="flex flex-col justify-between gap-4 xl:flex-row xl:items-center">

          {/* Heading */}

          <div className="flex min-w-0 flex-1 items-center gap-3">

            <Zap className="h-5 w-5 shrink-0 text-emerald-600" />

            <div className="min-w-0">

              <h2 className="text-lg font-bold text-slate-900">
                Smart Irrigation &amp; Motor Control
              </h2>

              <p className="text-xs text-slate-500">
                Manual Mode · Simulated Relays · Physical Hardware Disabled
              </p>

            </div>

          </div>

          {/* All Header Controls */}
          <div className="flex flex-wrap items-center gap-3">

            {/* Pumps Running Count */}

            <div className="flex h-11 items-center gap-3 rounded-xl border border-slate-200 bg-slate-50 px-4">

              <span className="whitespace-nowrap text-sm font-medium text-slate-500">
                Pumps Running
              </span>

              <span className="whitespace-nowrap text-sm font-bold tabular-nums text-slate-900">
                {runningCount} / 2
              </span>

            </div>

            {/* Emergency Stop Button */}

            <button
              type="button"
              onClick={confirmEmergency}
              disabled={!canEmergencyStop}
              title="Stop both pumps immediately"
              className="
                inline-flex h-11 shrink-0
                items-center justify-center gap-2
                whitespace-nowrap rounded-xl
                bg-red-600 px-5
                text-sm font-bold text-white
                transition-colors
                hover:bg-red-700
                disabled:cursor-not-allowed
                disabled:bg-slate-200
                disabled:text-slate-400
              "
            >

              {emergencyPending ? (

                <Loader2 className="h-4 w-4 animate-spin" />

              ) : (

                <ShieldAlert className="h-4 w-4" />

              )}

              {emergencyPending
                ? 'Stopping...'
                : 'Emergency Stop'}

            </button>

            {/* RESET EMERGENCY STOP BUTTON */}
            {/* Always visible */}

            <button
              type="button"
              onClick={confirmResetEmergency}
              disabled={!canResetEmergency}
              title={
                canResetEmergency
                  ? 'Release emergency safety lockout'
                  : 'Available when emergency stop is active and both pumps are confirmed OFF'
              }
              className="
                inline-flex h-11 shrink-0
                items-center justify-center gap-2
                whitespace-nowrap rounded-xl
                bg-emerald-600 px-5
                text-sm font-bold text-white
                transition-colors
                hover:bg-emerald-700
                disabled:cursor-not-allowed
                disabled:bg-slate-200
                disabled:text-slate-400
              "
            >

              {resetLoading ? (

                <Loader2 className="h-4 w-4 animate-spin" />

              ) : (

                <RotateCcw className="h-4 w-4" />

              )}

              {resetLoading
                ? 'Resetting...'
                : 'Reset Emergency Stop'}

            </button>

          </div>

        </div>

        {/* Emergency Lockout Warning */}

        {emergencyActive && (

          <div className="mt-5 flex items-start gap-3 rounded-xl border border-red-200 bg-red-50 p-4">

            <Lock className="mt-0.5 h-5 w-5 shrink-0 text-red-600" />

            <div>

              <h3 className="text-sm font-bold text-red-700">

                {emergencyKnown
                  ? 'Emergency Stop / Safety Lockout'
                  : 'Checking Emergency Status'}

              </h3>

              <p className="mt-1 text-xs leading-relaxed text-red-600">

                {!emergencyKnown
                  ? 'Waiting for Firebase emergency status.'
                  : bothOff
                    ? 'Both pumps are confirmed OFF. Click Reset Emergency Stop when it is safe to resume manual control.'
                    : 'Motor startup is locked. Waiting for both pumps to confirm OFF.'}

              </p>

            </div>

          </div>

        )}

      </div>

      {/* ============================================= */}
      {/* MOTOR CARDS */}
      {/* ============================================= */}

      <div className="grid grid-cols-1 items-stretch gap-6 md:grid-cols-2">

        {MOTORS.map((motor) => {

          const status = motorStatus?.[motor.id];

          const state = confirmedState(status);

          const isOn = state === 'ON';

          const isOff = state === 'OFF';

          const request = pending[motor.id];

          const busy =
            Boolean(request) ||
            emergencyPending ||
            resetLoading;

          const green =
            motor.accent === 'emerald';

          return (

            <article
              key={motor.id}
              className="flex h-full min-w-0 flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm"
            >

              {/* Motor Card Header */}

              <div className="flex min-h-24 flex-wrap items-center justify-between gap-3 border-b border-slate-100 p-5">

                <div className="flex min-w-0 items-center gap-3">

                  <div
                    className={`
                      flex h-11 w-11 shrink-0
                      items-center justify-center rounded-xl
                      ${
                        isOn
                          ? green
                            ? 'bg-emerald-600 text-white'
                            : 'bg-teal-600 text-white'
                          : 'bg-slate-100 text-slate-500'
                      }
                    `}
                  >

                    <Waves className="h-6 w-6" />

                  </div>

                  <div className="min-w-0">

                    <h3 className="text-base font-bold leading-snug text-slate-900">
                      {motor.name}
                    </h3>

                    <p className="mt-1 text-xs text-slate-500">
                      Motor {motor.number} · {motor.id}
                    </p>

                  </div>

                </div>

                {/* Motor Status Badge */}

                <span
                  className={`
                    inline-flex shrink-0 items-center
                    gap-1.5 rounded-full px-3 py-1
                    text-xs font-bold
                    ${
                      request
                        ? 'bg-amber-100 text-amber-800'
                        : isOn
                          ? 'bg-emerald-100 text-emerald-800'
                          : isOff
                            ? 'bg-slate-100 text-slate-700'
                            : 'bg-amber-100 text-amber-800'
                    }
                  `}
                >

                  {request ? (

                    <Loader2 className="h-3.5 w-3.5 animate-spin" />

                  ) : (

                    <span
                      className={`
                        h-2 w-2 rounded-full
                        ${
                          isOn
                            ? 'bg-emerald-500'
                            : isOff
                              ? 'bg-slate-400'
                              : 'bg-amber-500'
                        }
                      `}
                    />

                  )}

                  {request
                    ? 'PROCESSING'
                    : isOn
                      ? 'RUNNING (ON)'
                      : isOff
                        ? 'STOPPED (OFF)'
                        : 'STATUS UNKNOWN'}

                </span>

              </div>

              {/* Motor Information */}

              <div className="flex-1 space-y-4 p-5">

                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">

                  {/* Controller Status */}

                  <div className="min-w-0 rounded-xl border border-slate-100 bg-slate-50 p-3">

                    <p className="mb-2 text-xs text-slate-500">
                      Controller Status
                    </p>

                    <div className="flex items-center gap-2 text-sm font-semibold text-slate-800">

                      {state ? (

                        <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" />

                      ) : (

                        <AlertCircle className="h-4 w-4 shrink-0 text-amber-600" />

                      )}

                      {state
                        ? 'Confirmed'
                        : 'Unavailable'}

                    </div>

                  </div>

                  {/* Last Command ID */}

                  <div className="min-w-0 rounded-xl border border-slate-100 bg-slate-50 p-3">

                    <p className="mb-2 text-xs text-slate-500">
                      Last Command ID
                    </p>

                    <p
                      className="truncate font-mono text-xs font-semibold text-slate-800"
                      title={status?.last_command_id || ''}
                    >

                      {status?.last_command_id || '—'}

                    </p>

                  </div>

                </div>

                {/* Last State Update */}

                <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3 text-xs">

                  <span className="flex items-center gap-1.5 text-slate-500">

                    <Clock className="h-4 w-4" />

                    Last State Update

                  </span>

                  <span className="font-semibold text-slate-700">

                    {formatTime(status?.updated_at)}

                  </span>

                </div>

                {/* Pending Command */}

                {request && (

                  <div className="flex items-center gap-2 rounded-lg bg-amber-50 p-3 text-xs font-medium text-amber-800">

                    <Loader2 className="h-4 w-4 shrink-0 animate-spin" />

                    Waiting for {request.desiredState ? 'ON' : 'OFF'} confirmation…

                  </div>

                )}

                {/* Emergency Lock Indicator */}

                {emergencyActive && (

                  <div className="flex items-center gap-2 rounded-lg border border-red-100 bg-red-50 p-3 text-xs font-medium text-red-700">

                    <Lock className="h-4 w-4 shrink-0" />

                    Motor startup locked. Reset Emergency Stop to release the Motor Control.

                  </div>

                )}

              </div>

              {/* ===================================== */}
              {/* MOTOR CONTROL BUTTONS */}
              {/* ===================================== */}

              <div className="grid grid-cols-2 gap-3 border-t border-slate-100 bg-slate-50 p-5">

                {/* Turn ON */}

                <button
                  type="button"
                  onClick={() => confirmMotor(motor, true)}
                  disabled={
                    busy ||
                    isOn ||
                    emergencyActive ||
                    !emergencyKnown ||
                    !isOff
                  }
                  className={`
                    inline-flex min-h-11 items-center
                    justify-center gap-2 rounded-xl
                    px-3 py-2.5 text-sm font-bold
                    text-white transition-colors
                    ${
                      green
                        ? 'bg-emerald-600 hover:bg-emerald-700'
                        : 'bg-teal-600 hover:bg-teal-700'
                    }
                    disabled:cursor-not-allowed
                    disabled:bg-slate-200
                    disabled:text-slate-400
                  `}
                >

                  <Power className="h-4 w-4 shrink-0" />

                  Turn ON

                </button>

                {/* Turn OFF */}

                <button
                  type="button"
                  onClick={() => confirmMotor(motor, false)}
                  disabled={busy || isOff}
                  className="
                    inline-flex min-h-11 items-center
                    justify-center gap-2 rounded-xl
                    bg-red-600 px-3 py-2.5
                    text-sm font-bold text-white
                    transition-colors
                    hover:bg-red-700
                    disabled:cursor-not-allowed
                    disabled:bg-slate-200
                    disabled:text-slate-400
                  "
                >

                  <Power className="h-4 w-4 shrink-0" />

                  Turn OFF

                </button>

              </div>

            </article>

          );

        })}

      </div>

      {/* Footer Information */}

      <p className="text-xs leading-relaxed text-slate-500">

        Pump status updates after controller confirmation.
        Emergency Stop activates the safety lockout.
        Reset Emergency Stop releases the lockout without
        automatically restarting either pump.

      </p>

    </section>

  );
}
