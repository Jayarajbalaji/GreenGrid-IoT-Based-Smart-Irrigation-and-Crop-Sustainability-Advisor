import React, { useEffect } from 'react';
import { CheckCircle2, AlertTriangle, AlertCircle, X } from 'lucide-react';

export default function NotificationToast({ notification, onDismiss }) {
  useEffect(() => {
    if (!notification) return;
    const timer = setTimeout(() => {
      onDismiss();
    }, 6000);
    return () => clearTimeout(timer);
  }, [notification, onDismiss]);

  if (!notification) return null;

  const { type = 'success', message, title } = notification;

  const bgStyles = {
    success: 'bg-emerald-50 border-emerald-300 text-emerald-900',
    error: 'bg-red-50 border-red-300 text-red-900',
    warning: 'bg-amber-50 border-amber-300 text-amber-900',
    info: 'bg-sky-50 border-sky-300 text-sky-900'
  }[type] || 'bg-emerald-50 border-emerald-300 text-emerald-900';

  const Icon = {
    success: CheckCircle2,
    error: AlertCircle,
    warning: AlertTriangle,
    info: CheckCircle2
  }[type] || CheckCircle2;

  const iconColors = {
    success: 'text-emerald-600',
    error: 'text-red-600',
    warning: 'text-amber-600',
    info: 'text-sky-600'
  }[type] || 'text-emerald-600';

  return (
    <div className="fixed bottom-6 right-6 z-50 max-w-md w-full animate-slide-up">
      <div className={`p-4 rounded-2xl shadow-xl border flex items-start gap-3 backdrop-blur-md ${bgStyles}`}>
        <Icon className={`w-5 h-5 shrink-0 mt-0.5 ${iconColors}`} />
        <div className="flex-1">
          {title && <p className="font-semibold text-sm mb-0.5">{title}</p>}
          <p className="text-xs leading-relaxed">{message}</p>
        </div>
        <button
          onClick={onDismiss}
          className="p-1 hover:opacity-75 transition-opacity rounded-lg"
          aria-label="Dismiss"
        >
          <X className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
}
