import React from 'react';
import { Database, AlertCircle, RefreshCw } from 'lucide-react';

export default function EmptyState({
  title,
  description,
  actionText,
  onAction,
  icon: Icon = Database,
}) {
  return (
    <div className="flex flex-col items-center justify-center p-8 sm:p-12 text-center bg-white border border-slate-200/80 rounded-3xl shadow-2xs">
      <div className="w-16 h-16 mb-4 flex items-center justify-center bg-emerald-50 text-emerald-800 rounded-2xl border border-emerald-100">
        <Icon className="w-8 h-8" />
      </div>
      <h3 className="text-lg sm:text-xl font-bold text-slate-900 mb-1.5">
        {title || 'No Records Available'}
      </h3>
      <p className="text-sm text-slate-500 max-w-md mb-6 leading-relaxed">
        {description || 'No matching data found for the selected commodity or mandi.'}
      </p>
      {onAction && (
        <button
          onClick={onAction}
          className="inline-flex items-center gap-2 px-5 py-2.5 bg-emerald-800 hover:bg-emerald-900 text-white text-sm font-bold rounded-xl transition shadow-xs active:scale-95 min-h-[44px]"
        >
          <RefreshCw className="w-4 h-4" />
          {actionText || 'Reload Data'}
        </button>
      )}
    </div>
  );
}