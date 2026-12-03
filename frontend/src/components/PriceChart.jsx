import React from 'react';
import {
  ResponsiveContainer,
  ComposedChart,
  Area,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
} from 'recharts';
import { TrendingUp, BarChart2, Sparkles, Info } from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import { formatCurrency, formatDate } from '../utils/formatters';

export default function PriceChart({
  data = [],
  forecastData = [],
  cropName,
  marketName,
  hasSelection = false,
}) {
  const { t, language, getCropName } = useLanguage();
  const hasActual = data && data.length > 0;
  const hasForecast = forecastData && forecastData.length > 0;

  if (!hasActual && !hasForecast) {
    return (
      <div className="bg-white border border-slate-200 rounded-3xl p-6 sm:p-8 text-center shadow-2xs">
        <div className="flex items-center justify-between mb-6 pb-4 border-b border-slate-100">
          <div className="text-left">
            <h3 className="text-base sm:text-lg font-bold text-slate-900 flex items-center gap-2">
              <TrendingUp className="w-5 h-5 text-emerald-700" />
              {t.chart.headerTitle}
            </h3>
            <p className="text-xs text-slate-500">
              {t.chart.headerSubtitle}
            </p>
          </div>
          <span className="text-xs font-bold px-3 py-1 bg-slate-100 text-slate-700 rounded-lg border border-slate-200">
            {t.chart.unitBadge}
          </span>
        </div>

        <div className="py-14 flex flex-col items-center justify-center">
          <div className="w-16 h-16 rounded-2xl bg-emerald-50 text-emerald-800 flex items-center justify-center mb-3.5 border border-emerald-100">
            <BarChart2 className="w-8 h-8" />
          </div>
          <h4 className="text-base font-bold text-slate-800 mb-1">
            {hasSelection ? t.common.emptyRecords : t.chart.noDataTitle}
          </h4>
          <p className="text-xs text-slate-500 max-w-sm leading-relaxed">
            {hasSelection ? t.common.emptyDesc : t.chart.noDataDesc}
          </p>
        </div>
      </div>
    );
  }

  // Sort actual observations chronologically
  const sortedActual = [...data].sort(
    (a, b) => new Date(a.date || a.observation_date) - new Date(b.date || b.observation_date)
  );

  const chartPoints = sortedActual.map((item) => {
    const rawD = item.date || item.observation_date;
    return {
      date: formatDate(rawD, language),
      rawDate: rawD,
      actualPrice: item.modal_price,
      minPrice: item.min_price,
      maxPrice: item.max_price,
      predictedPrice: null,
      confidenceLower: null,
      confidenceUpper: null,
      type: t.chart.actualSeries,
    };
  });

  // If there are forecast points, stitch the last actual point to ensure line continuity
  if (hasForecast && chartPoints.length > 0) {
    const lastPoint = chartPoints[chartPoints.length - 1];
    lastPoint.predictedPrice = lastPoint.actualPrice;
  }

  forecastData.forEach((f) => {
    chartPoints.push({
      date: formatDate(f.forecast_date, language),
      rawDate: f.forecast_date,
      actualPrice: null,
      predictedPrice: f.predicted_modal_price,
      confidenceLower: f.confidence_lower,
      confidenceUpper: f.confidence_upper,
      type: t.chart.forecastSeries,
    });
  });

  const displayCrop = cropName ? getCropName(cropName) : '';

  return (
    <div className="bg-white border border-slate-200 rounded-3xl p-6 sm:p-8 shadow-2xs space-y-4">
      {/* Chart Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-100">
        <div>
          <h3 className="text-base sm:text-lg font-black text-slate-900 flex items-center gap-2">
            <TrendingUp className="w-5 h-5 text-emerald-800" />
            <span>{t.chart.headerTitle}</span>
            {displayCrop && (
              <span className="text-emerald-800 font-extrabold bg-emerald-50 px-2.5 py-0.5 rounded-lg border border-emerald-200/60 text-xs sm:text-sm">
                {displayCrop}
              </span>
            )}
          </h3>
          <p className="text-xs text-slate-500 mt-0.5">
            {marketName
              ? `${marketName} • ${t.chart.headerSubtitle}`
              : t.chart.headerSubtitle}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          {hasForecast && (
            <span className="font-bold px-2.5 py-1 bg-indigo-50 text-indigo-900 border border-indigo-200/80 rounded-lg flex items-center gap-1">
              <Sparkles className="w-3.5 h-3.5 text-indigo-700" />
              {t.chart.forecastSeries}
            </span>
          )}
          <span className="font-bold px-2.5 py-1 bg-slate-100 text-slate-700 border border-slate-200 rounded-lg">
            {t.chart.unitBadge}
          </span>
        </div>
      </div>

      {/* Main Chart Graphic */}
      <div className="w-full h-80 sm:h-96 pt-2">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={chartPoints} margin={{ top: 10, right: 15, left: 5, bottom: 20 }}>
            <defs>
              <linearGradient id="actualPriceGradient" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#047857" stopOpacity={0.2} />
                <stop offset="95%" stopColor="#047857" stopOpacity={0.0} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" vertical={false} />
            <XAxis
              dataKey="date"
              stroke="#64748b"
              fontSize={11}
              tickLine={false}
              interval="preserveStartEnd"
              tickMargin={8}
            />
            <YAxis
              stroke="#64748b"
              fontSize={11}
              tickLine={false}
              tickFormatter={(v) => `₹${v.toLocaleString('en-IN')}`}
              domain={['auto', 'auto']}
              tickMargin={6}
            />
            <Tooltip
              content={({ active, payload }) => {
                if (active && payload && payload.length > 0) {
                  const pt = payload[0].payload;
                  const isActual = pt.actualPrice !== null;
                  return (
                    <div className="bg-slate-900 text-white p-3 rounded-xl shadow-xl border border-slate-700 text-xs space-y-1 min-w-[160px]">
                      <div className="flex items-center justify-between text-slate-300 pb-1 border-b border-slate-700">
                        <span className="font-semibold">{pt.date}</span>
                        <span
                          className={`text-[10px] font-bold px-1.5 py-0.5 rounded ${
                            isActual ? 'bg-emerald-800 text-emerald-200' : 'bg-indigo-800 text-indigo-200'
                          }`}
                        >
                          {pt.type}
                        </span>
                      </div>
                      {isActual ? (
                        <>
                          <div className="flex justify-between font-bold text-sm text-emerald-300 pt-0.5">
                            <span>{t.chart.tooltipActual}:</span>
                            <span>{formatCurrency(pt.actualPrice, language)}</span>
                          </div>
                          {pt.minPrice && (
                            <div className="flex justify-between text-slate-400 text-[11px]">
                              <span>{t.chart.tooltipMinMax}:</span>
                              <span>
                                ₹{pt.minPrice} - ₹{pt.maxPrice}
                              </span>
                            </div>
                          )}
                        </>
                      ) : (
                        <>
                          <div className="flex justify-between font-bold text-sm text-indigo-300 pt-0.5">
                            <span>{t.chart.tooltipForecast}:</span>
                            <span>{formatCurrency(pt.predictedPrice, language)}</span>
                          </div>
                          {pt.confidenceLower && (
                            <div className="flex justify-between text-slate-400 text-[11px]">
                              <span>{t.chart.tooltipConfidence}:</span>
                              <span>
                                ₹{pt.confidenceLower} - ₹{pt.confidenceUpper}
                              </span>
                            </div>
                          )}
                        </>
                      )}
                    </div>
                  );
                }
                return null;
              }}
            />
            <Legend
              verticalAlign="top"
              align="right"
              wrapperStyle={{ paddingBottom: '12px', fontSize: '12px' }}
              iconType="circle"
            />
            {/* Historical Actual Price Area & Line */}
            <Area
              type="monotone"
              dataKey="actualPrice"
              name={t.chart.actualSeries}
              stroke="#047857"
              strokeWidth={2.5}
              fill="url(#actualPriceGradient)"
              activeDot={{ r: 5, fill: '#047857' }}
              connectNulls={false}
            />
            {/* Forward ML Prediction Line */}
            {hasForecast && (
              <Line
                type="monotone"
                dataKey="predictedPrice"
                name={t.chart.forecastSeries}
                stroke="#4f46e5"
                strokeWidth={2.5}
                strokeDasharray="5 5"
                dot={{ r: 4, fill: '#4f46e5' }}
                activeDot={{ r: 6 }}
                connectNulls={true}
              />
            )}
          </ComposedChart>
        </ResponsiveContainer>
      </div>

      {/* Explanatory Footer Bar */}
      <div className="pt-2 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2 text-xs text-slate-500 bg-slate-50 p-3 rounded-xl border border-slate-100">
        <div className="flex items-center gap-1.5 text-slate-700 font-medium">
          <Info className="w-4 h-4 text-emerald-700 shrink-0" />
          <span>
            {t.chart.footerHistorical}
            {hasForecast && ` ${t.chart.footerForecast}`}
          </span>
        </div>
        <div className="text-[11px] text-slate-400">
          {t.common.sourceNotice}
        </div>
      </div>
    </div>
  );
}
