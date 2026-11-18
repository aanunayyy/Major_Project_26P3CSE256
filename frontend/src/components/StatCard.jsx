import React from 'react';

export default function StatCard({
  title,
  value,
  subtitle,
  icon: Icon,
  badgeText,
  colorScheme = 'emerald',
}) {
  const colorMap = {
    emerald: 'bg-emerald-50 text-emerald-800 border-emerald-200/60',
    amber: 'bg-amber-50 text-amber-800 border-amber-200/60',
    blue: 'bg-blue-50 text-blue-800 border-blue-200/60',
    purple: 'bg-purple-50 text-purple-800 border-purple-200/60',
  };

  return (
    <div className="bg-white rounded-2xl border border-slate-200/80 p-5 shadow-2xs hover:shadow-xs transition">
      <div className="flex items-start justify-between gap-3">
        <div className="space-y-1">
          <p className="text-xs font-bold uppercase tracking-wider text-slate-500">
            {title}
          </p>
          <div className="flex items-baseline gap-2 flex-wrap">
            <h3 className="text-2xl sm:text-3xl font-black text-slate-900 tracking-tight">
              {value}
            </h3>
            {badgeText && (
              <span className="text-[11px] font-bold px-2 py-0.5 rounded-md bg-slate-100 text-slate-700 border border-slate-200/60">
                {badgeText}
              </span>
            )}
          </div>
          {subtitle && (
            <p className="text-xs text-slate-500 font-medium pt-0.5">
              {subtitle}
            </p>
          )}
        </div>
        {Icon && (
          <div className={`p-3 rounded-xl border shrink-0 ${colorMap[colorScheme] || colorMap.emerald}`}>
            <Icon className="w-5 h-5 sm:w-6 sm:h-6" />
          </div>
        )}
      </div>
    </div>
  );
}