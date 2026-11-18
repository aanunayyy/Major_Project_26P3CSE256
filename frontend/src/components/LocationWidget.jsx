import React, { useState } from 'react';
import { MapPin, RefreshCw, Info } from 'lucide-react';
import { useLocation } from '../context/LocationContext';
import { useLanguage } from '../context/LanguageContext';

export default function LocationWidget() {
  const { location, loading, refreshLocation } = useLocation();
  const { t, language } = useLanguage();
  const [showTooltip, setShowTooltip] = useState(false);

  // Derive display text
  const isSuccess = location && location.status === 'success' && (location.city || location.region);
  const displayText = isSuccess
    ? `${location.city ? `${location.city}, ` : ''}${location.region || location.country || ''}`
    : null;

  return (
    <div className="relative inline-flex items-center">
      <div
        className="flex items-center gap-1.5 px-2.5 py-1 rounded-xl bg-slate-100 hover:bg-slate-200/80 border border-slate-200 text-xs font-semibold text-slate-700 transition cursor-help min-h-[36px]"
        onMouseEnter={() => setShowTooltip(true)}
        onMouseLeave={() => setShowTooltip(false)}
        onClick={() => setShowTooltip((prev) => !prev)}
        title={displayText ? `${displayText} (Approximate IP-based)` : (t.location?.tooltipDesc || 'IP-based approximate regional location')}
        role="status"
        aria-label="Approximate Location"
      >
        <MapPin
          className={`w-3.5 h-3.5 shrink-0 ${
            loading
              ? 'text-slate-400 animate-pulse'
              : isSuccess
              ? 'text-emerald-700'
              : 'text-amber-600'
          }`}
        />

        {loading ? (
          <span className="text-[11px] text-slate-400 flex items-center gap-1">
            <RefreshCw className="w-2.5 h-2.5 animate-spin" />
            <span className="hidden sm:inline">{t.location?.locating || 'Locating...'}</span>
          </span>
        ) : isSuccess ? (
          <span className="text-[11px] font-bold text-slate-800 max-w-[75px] xl:max-w-[115px] truncate">
            {displayText}
          </span>
        ) : (
          <span className="text-[11px] font-medium text-slate-500 max-w-[80px] xl:max-w-[100px] truncate">
            {t.location?.unavailable || 'Location n/a'}
          </span>
        )}

        <button
          type="button"
          onClick={(e) => {
            e.stopPropagation();
            refreshLocation();
          }}
          disabled={loading}
          className="ml-0.5 p-0.5 text-slate-400 hover:text-emerald-800 rounded transition"
          title={t.common?.refresh || 'Refresh'}
          aria-label="Refresh location"
        >
          <RefreshCw className={`w-3 h-3 ${loading ? 'animate-spin' : ''}`} />
        </button>
      </div>

      {/* Floating Explanatory Tooltip */}
      {showTooltip && (
        <div className="absolute top-full right-0 sm:left-0 sm:right-auto mt-2 z-50 w-64 p-3 bg-slate-900 text-white rounded-2xl shadow-xl text-[11px] space-y-1.5 animate-fadeIn">
          <div className="flex items-center justify-between text-emerald-400 font-bold border-b border-slate-800 pb-1">
            <span className="flex items-center gap-1">
              <Info className="w-3 h-3" />
              <span>{t.location?.tooltipTitle || 'Approximate Location'}</span>
            </span>
            <span className="text-[10px] bg-slate-800 px-1.5 py-0.5 rounded text-slate-300">
              IP-based
            </span>
          </div>
          <p className="text-slate-300 leading-relaxed">
            {t.location?.tooltipDesc ||
              'Regional location is approximated from network routing. GPS precision is not accessed.'}
          </p>
          {isSuccess && location.region && (
            <div className="pt-1 text-[10px] text-emerald-300 font-medium">
              ✓ {t.location?.detectedState || 'Detected Region'}: <strong>{location.region}</strong>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
