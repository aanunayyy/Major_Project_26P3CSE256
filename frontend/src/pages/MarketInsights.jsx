import React, { useState, useEffect } from 'react';
import {
  PieChart,
  TrendingUp,
  TrendingDown,
  Calendar,
  RefreshCw,
  AlertCircle,
  Database,
  BarChart3,
  ShieldAlert,
  Activity,
  ArrowUpRight,
  ArrowDownRight,
  Sparkles,
  Info,
  ChevronDown,
} from 'lucide-react';
import { api } from '../services/api';
import { useLanguage } from '../context/LanguageContext';
import StatCard from '../components/StatCard';
import EmptyState from '../components/EmptyState';

export default function MarketInsights() {
  const {
    t,
    language,
    getCropName,
    formatCurrency,
    formatDate,
    formatNumber,
    RISK_LEVEL_TRANSLATIONS,
    TREND_DIRECTION_TRANSLATIONS,
    ANOMALY_TYPE_TRANSLATIONS,
  } = useLanguage();

  const [summary, setSummary] = useState(null);
  const [crops, setCrops] = useState([]);
  const [varieties, setVarieties] = useState([]);
  const [markets, setMarkets] = useState([]);
  const [selectedCropId, setSelectedCropId] = useState('');
  const [selectedVariety, setSelectedVariety] = useState('');
  const [selectedMarketId, setSelectedMarketId] = useState('');

  const [metadataLoaded, setMetadataLoaded] = useState(false);
  const [filtersSyncedKey, setFiltersSyncedKey] = useState('');
  const [optionsLoading, setOptionsLoading] = useState(false);

  const [riskData, setRiskData] = useState(null);
  const [anomalyData, setAnomalyData] = useState(null);
  const [riskError, setRiskError] = useState(null);
  const [anomalyError, setAnomalyError] = useState(null);

  const [loading, setLoading] = useState(true);
  const [deepDiveLoading, setDeepDiveLoading] = useState(false);
  const [error, setError] = useState(null);

  // Load summary and initial crop list
  const loadInitialData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [sumData, cropsData] = await Promise.all([
        api.getInsightsSummary(),
        api.getCrops(),
      ]);
      setSummary(sumData);
      setCrops(cropsData || []);

      if (cropsData && cropsData.length > 0 && !selectedCropId) {
        setSelectedCropId(String(cropsData[0].id));
      }
      setMetadataLoaded(true);
    } catch (err) {
      console.error('Failed to load insights summary:', err);
      setError(t.common.error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadInitialData();
  }, []);

  // Sync supported varieties & valid mandis whenever commodity or variety changes
  useEffect(() => {
    if (!metadataLoaded || !selectedCropId) return;
    let cancelled = false;

    async function syncDependentFilters() {
      setOptionsLoading(true);
      try {
        const varsRes = await api.getCropVarieties(selectedCropId).catch(() => []);
        if (cancelled) return;
        const cleanVars = varsRes || [];
        setVarieties(cleanVars);

        const nextVariety = selectedVariety && cleanVars.includes(selectedVariety) ? selectedVariety : '';
        if (nextVariety !== selectedVariety) {
          setSelectedVariety(nextVariety);
        }

        const mktsRes = await api.getMarkets({
          crop_id: selectedCropId,
          variety: nextVariety || undefined,
        });
        if (cancelled) return;
        const cleanMarkets = mktsRes || [];
        setMarkets(cleanMarkets);

        const nextMarketId =
          selectedMarketId && cleanMarkets.some((m) => String(m.id) === String(selectedMarketId))
            ? String(selectedMarketId)
            : cleanMarkets.length > 0
            ? String(cleanMarkets[0].id)
            : '';

        if (nextMarketId !== selectedMarketId) {
          setSelectedMarketId(nextMarketId);
        }

        setFiltersSyncedKey(`${selectedCropId}|${nextVariety}|${nextMarketId}`);
      } catch (err) {
        if (!cancelled) {
          console.error('Failed to load dependent market options:', err);
          setMarkets([]);
          setSelectedMarketId('');
          setFiltersSyncedKey(`${selectedCropId}|${selectedVariety}|`);
        }
      } finally {
        if (!cancelled) {
          setOptionsLoading(false);
        }
      }
    }

    syncDependentFilters();
    return () => {
      cancelled = true;
    };
  }, [metadataLoaded, selectedCropId, selectedVariety]);

  const currentFilterKey = `${selectedCropId}|${selectedVariety}|${selectedMarketId}`;

  // Fetch Risk & Anomaly deep dive once crop, variety, and market filters are aligned
  useEffect(() => {
    if (!metadataLoaded || !selectedCropId || filtersSyncedKey !== currentFilterKey) return;

    if (!selectedMarketId) {
      setRiskData({ status: 'insufficient_data', observations_count: 0 });
      setAnomalyData({ status: 'insufficient_baseline', total_records_analyzed: 0, anomalies_detected_count: 0, anomalies: [] });
      setRiskError(null);
      setAnomalyError(null);
      return;
    }

    let cancelled = false;

    async function fetchDeepDive() {
      setDeepDiveLoading(true);
      setRiskError(null);
      setAnomalyError(null);
      try {
        const activeVariety = selectedVariety || null;
        const [rData, aData] = await Promise.allSettled([
          api.getMarketRisk(Number(selectedCropId), Number(selectedMarketId), 30, activeVariety),
          api.getPriceAnomalies(Number(selectedCropId), Number(selectedMarketId), 21, 2.5, activeVariety),
        ]);

        if (cancelled) return;

        if (rData.status === 'fulfilled') {
          setRiskData(rData.value);
          setRiskError(null);
        } else {
          console.warn('Risk data fetch unsuccessful:', rData.reason);
          setRiskData(null);
          setRiskError(rData.reason?.message || t.insights.riskFetchError);
        }

        if (aData.status === 'fulfilled') {
          setAnomalyData(aData.value);
          setAnomalyError(null);
        } else {
          console.warn('Anomaly data fetch unsuccessful:', aData.reason);
          setAnomalyData(null);
          setAnomalyError(aData.reason?.message || t.insights.anomalyFetchError);
        }
      } catch (err) {
        if (!cancelled) {
          console.error('Deep dive fetch error:', err);
          setRiskError(t.insights.riskFetchError);
          setAnomalyError(t.insights.anomalyFetchError);
        }
      } finally {
        if (!cancelled) {
          setDeepDiveLoading(false);
        }
      }
    }

    fetchDeepDive();
    return () => {
      cancelled = true;
    };
  }, [metadataLoaded, filtersSyncedKey, currentFilterKey]);

  const handleCropChange = (newCropId) => {
    setSelectedCropId(newCropId);
    setSelectedVariety('');
    setVarieties([]);
    setRiskData(null);
    setAnomalyData(null);
    setRiskError(null);
    setAnomalyError(null);
  };

  const handleVarietyChange = (newVariety) => {
    setSelectedVariety(newVariety);
    setRiskData(null);
    setAnomalyData(null);
    setRiskError(null);
    setAnomalyError(null);
  };

  // Derived safe metrics from riskData
  const rawRiskLevel = (riskData?.risk_level || (riskData?.coefficient_of_variation_pct != null
    ? (riskData.coefficient_of_variation_pct < 2.5 ? 'LOW' : riskData.coefficient_of_variation_pct <= 6.0 ? 'MODERATE' : 'HIGH')
    : 'LOW')).toUpperCase();

  const riskLabel = RISK_LEVEL_TRANSLATIONS && RISK_LEVEL_TRANSLATIONS[rawRiskLevel]
    ? RISK_LEVEL_TRANSLATIONS[rawRiskLevel][language]
    : rawRiskLevel;

  const rawMomentum = (riskData?.trend_direction || riskData?.momentum_direction || 'STABLE').toUpperCase();
  const momentumLabel = TREND_DIRECTION_TRANSLATIONS && TREND_DIRECTION_TRANSLATIONS[rawMomentum]
    ? TREND_DIRECTION_TRANSLATIONS[rawMomentum][language]
    : rawMomentum;

  const rawChange = riskData?.price_change_pct ?? riskData?.recent_7d_change_pct ?? null;
  const changeFormatted = rawChange != null
    ? `${rawChange > 0 ? '+' : ''}${Number(rawChange).toFixed(1)}`
    : '—';

  const cvFormatted = riskData?.coefficient_of_variation_pct != null
    ? Number(riskData.coefficient_of_variation_pct).toFixed(1)
    : (riskData?.historical_volatility != null ? (Number(riskData.historical_volatility) * 100).toFixed(1) : null);

  const meanPriceVal = riskData?.mean_price ?? null;
  const stdDevVal = riskData?.std_dev_price ?? riskData?.std_dev ?? null;
  const minPriceVal = riskData?.min_price ?? null;
  const maxPriceVal = riskData?.max_price ?? null;
  const spreadVal = (maxPriceVal != null && minPriceVal != null) ? (maxPriceVal - minPriceVal) : null;

  // Anomalies safe access
  const totalAnalyzed = anomalyData?.total_records_analyzed ?? 0;
  const totalAnomalies = anomalyData?.anomalies_detected_count ?? anomalyData?.total_anomalies_detected ?? (anomalyData?.anomalies?.length ?? 0);
  const anomalyList = Array.isArray(anomalyData?.anomalies) ? anomalyData.anomalies : [];

  return (
    <div className="space-y-8 max-w-7xl mx-auto pb-10">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-1.5 px-3 py-1 bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-bold rounded-full mb-2">
            <PieChart className="w-3.5 h-3.5 text-emerald-700" />
            <span>{t.insights.badge}</span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-black text-slate-900 tracking-tight">
            {t.insights.title}
          </h1>
          <p className="text-sm sm:text-base text-slate-600 mt-1 max-w-2xl leading-relaxed">
            {t.insights.subtitle}
          </p>
        </div>
        <button
          onClick={loadInitialData}
          disabled={loading}
          className="min-h-[44px] inline-flex items-center gap-2 px-5 py-2.5 bg-white border border-slate-200 text-slate-800 hover:bg-slate-50 rounded-xl text-sm font-bold transition shadow-2xs active:scale-95 disabled:opacity-50"
        >
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          <span>{loading ? t.common.loading : t.common.refresh}</span>
        </button>
      </div>

      {/* Error Alert with Retry */}
      {error && (
        <div className="bg-rose-50 border border-rose-200 text-rose-800 p-4 rounded-2xl text-sm flex items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <AlertCircle className="w-5 h-5 shrink-0 text-rose-600" />
            <span>{error}</span>
          </div>
          <button
            onClick={loadInitialData}
            className="px-3 py-1 bg-rose-600 text-white rounded-lg text-xs font-bold hover:bg-rose-700 transition"
          >
            {t.common.refresh}
          </button>
        </div>
      )}

      {/* Loading Skeletons */}
      {loading ? (
        <div className="space-y-8 animate-pulse">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {[1, 2, 3, 4].map((i) => (
              <div key={i} className="h-28 bg-slate-100 rounded-3xl" />
            ))}
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            <div className="h-44 bg-slate-100 rounded-3xl" />
            <div className="h-44 bg-slate-100 rounded-3xl" />
          </div>
          <div className="h-72 bg-slate-100 rounded-3xl" />
        </div>
      ) : summary && summary.total_price_records > 0 ? (
        <div className="space-y-8">
          {/* Macro Overview Stat Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <StatCard
              title={t.insights.stats.crops}
              value={formatNumber(summary.total_crops)}
              icon={Database}
              colorScheme="emerald"
            />
            <StatCard
              title={t.insights.stats.mandis}
              value={formatNumber(summary.total_markets)}
              icon={BarChart3}
              colorScheme="blue"
            />
            <StatCard
              title={t.insights.stats.avgPrice}
              value={formatCurrency(summary.average_modal_price)}
              badgeText={t.common.inrQuintal}
              icon={TrendingUp}
              colorScheme="amber"
            />
            <StatCard
              title={t.insights.stats.span}
              value={`${formatDate(summary.earliest_date, language)} – ${formatDate(summary.latest_date, language)}`}
              icon={Calendar}
              colorScheme="purple"
            />
          </div>

          {/* Macro Extremes Section */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            <div className="bg-white border border-slate-200/90 rounded-3xl p-6 shadow-xs space-y-3">
              <div className="flex items-center justify-between pb-2 border-b border-slate-100">
                <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
                  {t.insights.extremes.highestTitle}
                </span>
                <span className="px-2.5 py-0.5 bg-emerald-50 text-emerald-800 text-xs font-bold rounded-lg border border-emerald-200">
                  {t.insights.extremes.highestBadge}
                </span>
              </div>
              {summary.sample_highest_priced ? (
                <div className="p-4 bg-emerald-50/70 border border-emerald-100 rounded-2xl">
                  <div className="text-3xl font-black text-emerald-950">
                    {formatCurrency(summary.sample_highest_priced.modal_price)}
                    <span className="text-xs font-normal text-emerald-800 ml-1.5">{t.common.perQuintal}</span>
                  </div>
                  <div className="text-sm font-bold text-slate-900 mt-2">
                    {getCropName(summary.sample_highest_priced.crop)} at {summary.sample_highest_priced.market}
                  </div>
                  <div className="text-xs text-slate-500 mt-1">
                    {t.insights.extremes.observedOn} {formatDate(summary.sample_highest_priced.date, language)}
                  </div>
                </div>
              ) : (
                <p className="text-xs text-slate-400">None available</p>
              )}
            </div>

            <div className="bg-white border border-slate-200/90 rounded-3xl p-6 shadow-xs space-y-3">
              <div className="flex items-center justify-between pb-2 border-b border-slate-100">
                <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
                  {t.insights.extremes.lowestTitle}
                </span>
                <span className="px-2.5 py-0.5 bg-blue-50 text-blue-800 text-xs font-bold rounded-lg border border-blue-200">
                  {t.insights.extremes.lowestBadge}
                </span>
              </div>
              {summary.sample_lowest_priced ? (
                <div className="p-4 bg-blue-50/70 border border-blue-100 rounded-2xl">
                  <div className="text-3xl font-black text-blue-950">
                    {formatCurrency(summary.sample_lowest_priced.modal_price)}
                    <span className="text-xs font-normal text-blue-800 ml-1.5">{t.common.perQuintal}</span>
                  </div>
                  <div className="text-sm font-bold text-slate-900 mt-2">
                    {getCropName(summary.sample_lowest_priced.crop)} at {summary.sample_lowest_priced.market}
                  </div>
                  <div className="text-xs text-slate-500 mt-1">
                    {t.insights.extremes.observedOn} {formatDate(summary.sample_lowest_priced.date, language)}
                  </div>
                </div>
              ) : (
                <p className="text-xs text-slate-400">None available</p>
              )}
            </div>
          </div>

          {/* Interactive Deep-Dive: Commodity & Mandi Risk & Anomaly Analyzer */}
          <div className="bg-white border border-slate-200/90 rounded-3xl p-6 sm:p-8 shadow-xs space-y-6">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-slate-100">
              <div>
                <h3 className="text-lg font-bold text-slate-900 flex items-center gap-2">
                  <Activity className="w-5 h-5 text-emerald-700" />
                  <span>{t.insights.deepDiveTitle}</span>
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  {t.insights.deepDiveSubtitle}
                </p>
              </div>

              {/* Filters */}
              <div className="flex flex-wrap items-center gap-3">
                <select
                  value={selectedCropId}
                  onChange={(e) => handleCropChange(e.target.value)}
                  className="min-h-[44px] px-3.5 py-2 bg-slate-50 border border-slate-300 rounded-xl text-xs sm:text-sm font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-emerald-700"
                >
                  {crops.map((c) => (
                    <option key={c.id} value={c.id}>{getCropName(c.name)}</option>
                  ))}
                </select>

                <select
                  value={selectedVariety}
                  onChange={(e) => handleVarietyChange(e.target.value)}
                  disabled={!selectedCropId || optionsLoading}
                  className="min-h-[44px] px-3.5 py-2 bg-slate-50 border border-slate-300 rounded-xl text-xs sm:text-sm font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-emerald-700 disabled:opacity-60"
                >
                  {varieties.length === 0 ? (
                    <option value="">{t.cropPrices.noVarieties}</option>
                  ) : (
                    <>
                      <option value="">{t.cropPrices.allVarieties} ({varieties.length})</option>
                      {varieties.map((v) => (
                        <option key={v} value={v}>{v}</option>
                      ))}
                    </>
                  )}
                </select>

                <select
                  value={selectedMarketId}
                  onChange={(e) => setSelectedMarketId(e.target.value)}
                  disabled={optionsLoading}
                  className="min-h-[44px] px-3.5 py-2 bg-slate-50 border border-slate-300 rounded-xl text-xs sm:text-sm font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-emerald-700 disabled:opacity-60"
                >
                  {markets.length === 0 ? (
                    <option value="">{t.common.emptyRecords}</option>
                  ) : (
                    markets.map((m) => (
                      <option key={m.id} value={m.id}>{m.name} ({m.state})</option>
                    ))
                  )}
                </select>
              </div>
            </div>

            {/* Risk & Volatility Results */}
            {deepDiveLoading ? (
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 animate-pulse">
                {[1, 2, 3, 4].map((i) => (
                  <div key={i} className="h-28 bg-slate-100 rounded-2xl" />
                ))}
              </div>
            ) : riskError ? (
              <div className="p-4 bg-rose-50 border border-rose-200 rounded-2xl text-xs text-rose-800 flex items-center gap-2.5">
                <AlertCircle className="w-4 h-4 text-rose-600 shrink-0" />
                <span>{riskError}</span>
              </div>
            ) : riskData && riskData.status !== 'insufficient_data' ? (
              <div className="space-y-4">
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                  {/* Card 1: Volatility Level */}
                  <div className="p-4 bg-slate-50 rounded-2xl border border-slate-200">
                    <div className="text-xs font-semibold text-slate-500">{t.insights.riskCards.volatility}</div>
                    <div className="text-xl font-extrabold text-slate-900 my-1 flex items-center gap-2">
                      <span
                        className={`px-2.5 py-0.5 rounded-full text-xs font-extrabold ${
                          rawRiskLevel === 'LOW'
                            ? 'bg-emerald-100 text-emerald-800'
                            : rawRiskLevel === 'MODERATE'
                            ? 'bg-amber-100 text-amber-800'
                            : 'bg-rose-100 text-rose-800'
                        }`}
                      >
                        {riskLabel}
                      </span>
                    </div>
                    <div className="text-xs text-slate-500">
                      {cvFormatted != null
                        ? t('insights.riskCards.variance', { val: cvFormatted })
                        : 'Variance: —'}
                    </div>
                  </div>

                  {/* Card 2: Trend Momentum */}
                  <div className="p-4 bg-slate-50 rounded-2xl border border-slate-200">
                    <div className="text-xs font-semibold text-slate-500">{t.insights.riskCards.momentum}</div>
                    <div className="text-xl font-extrabold text-slate-900 my-1 flex items-center gap-1.5">
                      {rawMomentum === 'UPWARD' && (
                        <TrendingUp className="w-5 h-5 text-emerald-600" />
                      )}
                      {rawMomentum === 'DOWNWARD' && (
                        <TrendingDown className="w-5 h-5 text-rose-600" />
                      )}
                      {rawMomentum === 'STABLE' && (
                        <Activity className="w-5 h-5 text-slate-600" />
                      )}
                      <span>{momentumLabel}</span>
                    </div>
                    <div className="text-xs text-slate-500">
                      {t('insights.riskCards.change', { val: changeFormatted })}
                    </div>
                  </div>

                  {/* Card 3: 30-Day Modal Price */}
                  <div className="p-4 bg-slate-50 rounded-2xl border border-slate-200">
                    <div className="text-xs font-semibold text-slate-500">{t.insights.riskCards.avgPrice}</div>
                    <div className="text-xl font-extrabold text-slate-900 my-1">
                      {meanPriceVal != null ? formatCurrency(meanPriceVal) : '—'}
                    </div>
                    <div className="text-xs text-slate-500">
                      {stdDevVal != null
                        ? t('insights.riskCards.stdDev', { val: formatCurrency(stdDevVal) })
                        : 'Std Dev: —'}
                    </div>
                  </div>

                  {/* Card 4: Spread Band */}
                  <div className="p-4 bg-slate-50 rounded-2xl border border-slate-200">
                    <div className="text-xs font-semibold text-slate-500">{t.insights.riskCards.spread}</div>
                    <div className="text-xl font-extrabold text-slate-900 my-1">
                      {spreadVal != null ? formatCurrency(spreadVal) : '—'}
                    </div>
                    <div className="text-xs text-slate-500">
                      {minPriceVal != null && maxPriceVal != null
                        ? t('insights.riskCards.minMax', {
                            min: formatCurrency(minPriceVal),
                            max: formatCurrency(maxPriceVal),
                          })
                        : 'Min/Max: —'}
                    </div>
                  </div>
                </div>

                {/* Risk Summary and Disclaimer Banner */}
                {riskData.risk_summary && (
                  <div className="p-3.5 bg-slate-50 border border-slate-200 rounded-2xl text-xs text-slate-600 flex items-start gap-2.5">
                    <Info className="w-4 h-4 text-emerald-700 shrink-0 mt-0.5" />
                    <div className="space-y-1">
                      <p className="font-medium text-slate-800">{riskData.risk_summary}</p>
                      {riskData.disclaimer && (
                        <p className="text-[11px] text-slate-500 italic">{riskData.disclaimer}</p>
                      )}
                    </div>
                  </div>
                )}
              </div>
            ) : (
              <div className="p-5 bg-slate-50 rounded-2xl border border-slate-200 text-xs text-slate-600 text-center space-y-1">
                <Info className="w-5 h-5 text-amber-600 mx-auto mb-1" />
                <p className="font-bold text-slate-800">{t.insights.insufficientData}</p>
                <p className="text-slate-500">
                  {language === 'hi'
                    ? 'विश्वसनीय सांख्यिकीय गणना के लिए कम से कम 10 दैनिक नीलामी भाव आवश्यक हैं।'
                    : 'A minimum of 10 daily auction observations are required to calculate statistically defensible volatility metrics.'}
                </p>
              </div>
            )}

            {/* Rolling 21-Day MAD Anomaly Section */}
            <div className="space-y-4 pt-4 border-t border-slate-100">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <h4 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                  <ShieldAlert className="w-4 h-4 text-amber-600" />
                  <span>{t.insights.anomalyTitle}</span>
                </h4>
                <span className="text-xs text-slate-500 font-medium">
                  {t('insights.anomalySubtitle', {
                    records: formatNumber(totalAnalyzed),
                    anomalies: formatNumber(totalAnomalies),
                  })}
                </span>
              </div>

              {deepDiveLoading ? (
                <div className="h-40 bg-slate-100 rounded-2xl animate-pulse" />
              ) : anomalyError ? (
                <div className="p-4 bg-rose-50 border border-rose-200 rounded-2xl text-xs text-rose-800 flex items-center gap-2">
                  <AlertCircle className="w-4 h-4 text-rose-600 shrink-0" />
                  <span>{anomalyError}</span>
                </div>
              ) : anomalyData?.status === 'insufficient_baseline' ? (
                <div className="p-4 bg-amber-50/70 border border-amber-200 rounded-2xl text-xs text-amber-900 flex items-center gap-2">
                  <Info className="w-4 h-4 text-amber-700 shrink-0" />
                  <span>{t.insights.insufficientAnomalies}</span>
                </div>
              ) : anomalyList.length > 0 ? (
                <div className="border border-slate-200 rounded-2xl overflow-hidden shadow-2xs">
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs text-slate-700">
                      <thead className="bg-slate-50 border-b border-slate-200 text-slate-500 uppercase font-bold">
                        <tr>
                          <th className="px-4 py-3">{t.insights.anomalyTable.date}</th>
                          <th className="px-4 py-3">{t.insights.anomalyTable.price}</th>
                          <th className="px-4 py-3">{t.insights.anomalyTable.median}</th>
                          <th className="px-4 py-3">{t.insights.anomalyTable.zScore}</th>
                          <th className="px-4 py-3">{t.insights.anomalyTable.type}</th>
                          <th className="px-4 py-3 text-right">{t.insights.anomalyTable.interpretation}</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100 font-medium">
                        {anomalyList.map((a, i) => {
                          const obsPrice = a.modal_price ?? a.actual_modal_price ?? 0;
                          const medPrice = a.window_median_price ?? a.rolling_median ?? 0;
                          const zSc = a.modified_z_score != null ? Number(a.modified_z_score).toFixed(2) : '—';
                          const isSpike = a.anomaly_type === 'SPIKE' || (a.alert_type && a.alert_type.toLowerCase().includes('spike'));

                          return (
                            <tr key={i} className="hover:bg-slate-50/80 transition">
                              <td className="px-4 py-3 font-bold text-slate-900">{formatDate(a.observation_date, language)}</td>
                              <td className="px-4 py-3 font-extrabold text-slate-900">{formatCurrency(obsPrice)}</td>
                              <td className="px-4 py-3 text-slate-500">{formatCurrency(medPrice)}</td>
                              <td className="px-4 py-3 font-mono font-bold text-slate-700">{zSc}σ</td>
                              <td className="px-4 py-3">
                                <span
                                  className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold ${
                                    isSpike
                                      ? 'bg-emerald-50 text-emerald-800 border border-emerald-200'
                                      : 'bg-rose-50 text-rose-800 border border-rose-200'
                                  }`}
                                >
                                  {isSpike ? <ArrowUpRight className="w-3 h-3" /> : <ArrowDownRight className="w-3 h-3" />}
                                  <span>
                                    {isSpike
                                      ? (ANOMALY_TYPE_TRANSLATIONS?.SPIKE?.[language] || 'PRICE SPIKE')
                                      : (ANOMALY_TYPE_TRANSLATIONS?.DROP?.[language] || 'PRICE DROP')}
                                  </span>
                                </span>
                              </td>
                              <td className="px-4 py-3 text-right text-slate-600">
                                {isSpike ? t.insights.interpretationSpike : t.insights.interpretationDrop}
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                </div>
              ) : (
                <div className="p-4 bg-emerald-50/60 border border-emerald-100 rounded-2xl text-xs text-emerald-800 flex items-center gap-2">
                  <Sparkles className="w-4 h-4 text-emerald-600 shrink-0" />
                  <span>{t.insights.noAnomalies}</span>
                </div>
              )}

              {/* Methodology footer */}
              {anomalyData?.methodology && (
                <div className="text-[11px] text-slate-400 italic pt-1">
                  * {anomalyData.methodology}
                </div>
              )}
            </div>
          </div>
        </div>
      ) : (
        <EmptyState
          title={t.cropPrices.noResultsTitle}
          description={t.common.emptyDesc}
          actionText={t.common.refresh}
          onAction={loadInitialData}
        />
      )}
    </div>
  );
}
