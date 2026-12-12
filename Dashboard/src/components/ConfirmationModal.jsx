
import React from 'react';
import {
  AlertTriangle,
  Power,
  ShieldAlert,
  X
} from 'lucide-react';

const modalStyles = `
  .pump-modal-overlay {
    position: fixed;
    inset: 0;
    z-index: 9999;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 20px;
    background: rgba(15, 23, 42, 0.45);
    backdrop-filter: blur(3px);
  }

  .pump-modal-card {
    width: 100%;
    max-width: 380px;
    max-height: calc(100dvh - 40px);
    overflow-y: auto;
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 18px;
    padding: 24px;
    box-shadow: 0 20px 60px rgba(0, 0, 0, 0.18);
    animation: pumpModalAppear 0.2s ease-out;
  }

  .pump-modal-card * {
    box-sizing: border-box;
  }

  .pump-modal-header {
    display: flex;
    align-items: flex-start;
    gap: 12px;
  }

  .pump-modal-icon {
    width: 42px;
    height: 42px;
    flex-shrink: 0;
    display: flex;
    align-items: center;
    justify-content: center;
    border-radius: 12px;
    background: #ecfdf5;
    color: #059669;
  }

  .pump-modal-icon.danger {
    background: #fef2f2;
    color: #dc2626;
  }

  .pump-modal-title {
    flex: 1;
    min-width: 0;
    padding-top: 8px;
    font-size: 17px;
    font-weight: 750;
    line-height: 1.4;
    color: #0f172a;
    margin: 0;
  }

  .pump-modal-close {
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    width: 30px;
    height: 30px;
    border: none;
    border-radius: 8px;
    background: transparent;
    color: #94a3b8;
    cursor: pointer;
  }

  .pump-modal-close:hover {
    background: #f1f5f9;
    color: #334155;
  }

  .pump-modal-message {
    margin: 18px 0 0;
    color: #64748b;
    font-size: 13px;
    line-height: 1.7;
  }

  .pump-modal-info {
    display: flex;
    align-items: flex-start;
    gap: 8px;
    margin-top: 14px;
    padding: 11px;
    background: #fffbeb;
    border: 1px solid #fde68a;
    border-radius: 10px;
    color: #92400e;
    font-size: 12px;
    line-height: 1.5;
  }

  .pump-modal-info svg {
    flex-shrink: 0;
  }

  .pump-modal-actions {
    display: flex;
    justify-content: flex-end;
    gap: 10px;
    margin-top: 22px;
    padding-top: 17px;
    border-top: 1px solid #f1f5f9;
  }

  .pump-modal-btn {
    min-height: 39px;
    padding: 10px 17px;
    border: none;
    border-radius: 10px;
    font-size: 12px;
    font-weight: 700;
    cursor: pointer;
    transition: background 0.2s ease;
  }

  .pump-modal-cancel {
    background: #f1f5f9;
    color: #475569;
  }

  .pump-modal-cancel:hover {
    background: #e2e8f0;
  }

  .pump-modal-confirm {
    background: #059669;
    color: #ffffff;
  }

  .pump-modal-confirm:hover {
    background: #047857;
  }

  .pump-modal-confirm.danger {
    background: #dc2626;
  }

  .pump-modal-confirm.danger:hover {
    background: #b91c1c;
  }

  @keyframes pumpModalAppear {
    from {
      opacity: 0;
      transform: translateY(8px) scale(0.97);
    }
    to {
      opacity: 1;
      transform: translateY(0) scale(1);
    }
  }

  @media (max-width: 420px) {
    .pump-modal-card {
      max-width: 340px;
      padding: 20px;
    }

    .pump-modal-title {
      font-size: 15px;
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .pump-modal-card {
      animation: none;
    }
  }
`;

export default function ConfirmationModal({
  isOpen,
  title,
  message,
  confirmText = 'Confirm',
  cancelText = 'Cancel',
  confirmVariant = 'primary',
  onConfirm,
  onCancel,
  metaInfo
}) {
  if (!isOpen) return null;

  const isDanger = confirmVariant === 'danger';

  return (
    <>
      <style>{modalStyles}</style>

      <div
        className="pump-modal-overlay"
        onMouseDown={(event) => {
          if (event.target === event.currentTarget) {
            onCancel?.();
          }
        }}
      >
        <div
          className="pump-modal-card"
          role="dialog"
          aria-modal="true"
          aria-labelledby="pump-modal-title"
          aria-describedby="pump-modal-message"
        >
          <div className="pump-modal-header">
            <div
              className={`pump-modal-icon ${
                isDanger ? 'danger' : ''
              }`}
            >
              {isDanger ? (
                <ShieldAlert size={21} />
              ) : (
                <Power size={21} />
              )}
            </div>

            <h3
              id="pump-modal-title"
              className="pump-modal-title"
            >
              {title}
            </h3>

            <button
              type="button"
              className="pump-modal-close"
              onClick={onCancel}
              aria-label="Close"
            >
              <X size={18} />
            </button>
          </div>

          <p
            id="pump-modal-message"
            className="pump-modal-message"
          >
            {message}
          </p>

          {metaInfo && (
            <div className="pump-modal-info">
              <AlertTriangle size={16} />
              <span>{metaInfo}</span>
            </div>
          )}

          <div className="pump-modal-actions">
            <button
              type="button"
              className="pump-modal-btn pump-modal-cancel"
              onClick={onCancel}
            >
              {cancelText}
            </button>

            <button
              type="button"
              className={`pump-modal-btn pump-modal-confirm ${
                isDanger ? 'danger' : ''
              }`}
              onClick={onConfirm}
            >
              {confirmText}
            </button>
          </div>
        </div>
      </div>
    </>
  );
}
