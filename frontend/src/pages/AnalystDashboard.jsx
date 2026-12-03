import React, { useState, useEffect, useMemo } from 'react';
import {
  BarChart3,
  TrendingUp,
  Layers,
  Activity,
  AlertCircle,
  Search,
  RefreshCw,
  CheckCircle2,
  Building2,
  Sprout,
  DollarSign,
  ArrowRight,
  Database,
  Cpu,
} from 'lucide-react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ComposedChart,
} from 'recharts';
import { api } from '../services/api';
import { useLanguage } from '../context/LanguageContext';
import { useAuth } from '../context/AuthContext';

export default function AnalystDashboard() {
  const { t, language, formatCurrency, formatDate, formatNumber, getCropName } = useLanguage();
  const { user, switchRole } = useAuth();

  const [activeTab, setActiveTab] = useState('overview'); // 'overview' | 'spreads' | 'trends' | 'volatility' | 'models'

  // Platform data states
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState(null);
  const [crops, setCrops] = useState([]);
  const [modelMetrics, setModelMetrics] = useState([]);
  const [analystData, setAnalystData] = useState(null);
  const [insightsSummary, setInsightsSummary] = useState(null);

  // Trend vs Arrivals tab filters & data (dynamically cascaded by crop -> variety -> market)
  const [trendCropId, setTrendCropId] = useState('');
  const [trendVariety, setTrendVariety] = useState('');
  const [trendVarieties, setTrendVarieties] = useState([]);
  const [trendMarkets, setTrendMarkets] = useState([]);
  const [trendMarketId, setTrendMarketId] = useState('');
  const [trendFiltersSyncedKey, setTrendFiltersSyncedKey] = useState('');
  const [trendData, setTrendData] = useState([]);
  const [trendMeta, setTrendMeta] = useState({ hasArrivalData: false, arrivalsDataPoints: 0, totalDataPoints: 0 });
  const [trendLoading, setTrendLoading] = useState(false);
  const [trendError, setTrendError] = useState(null);

  // Model search query
  const [modelSearch, setModelSearch] = useState('');

  // Initial load of genuine platform analytics
  useEffect(() => {
    let active = true;
    async function loadData() {
      setLoading(true);
      setLoadError(null);
      try {
        const [cList, mMetrics, aInsights, sInsights] = await Promise.all([
          api.getCrops(),
          api.getModelMetrics(null, null, 200),
          api.getAnalystInsights(),
          api.getInsightsSummary().catch(() => null),
        ]);

        if (!active) return;

        setCrops(cList || []);
        setModelMetrics(mMetrics || []);
        setAnalystData(aInsights || null);
        setInsightsSummary(sInsights || null);

        if (cList?.length > 0) {
          setTrendCropId(String(cList[0].id));
        }
      } catch (err) {
        console.error('Failed to load analyst dashboard data:', err);
        if (active) setLoadError(err.message || 'load_failed');
      } finally {
        if (active) setLoading(false);
      }
    }
    loadData();
    return () => {
      active = false;
    };
  }, []);

  // Cascade varieties and compatible mandis whenever selected commodity or variety changes
  useEffect(() => {
    let active = true;
    async function syncTrendFilters() {
      if (!trendCropId) {
        setTrendVarieties([]);
        setTrendMarkets([]);
        setTrendMarketId('');
        setTrendFiltersSyncedKey('');
        return;
      }

      const targetKey = `${trendCropId}|${trendVariety}`;
      try {
        const [varietiesRes, marketsRes] = await Promise.all([
          api.getCropVarieties(trendCropId).catch(() => []),
          api.getMarkets({
            crop_id: trendCropId,
            variety: trendVariety || undefined,
          }),
        ]);
        if (!active) return;

        const nextVarieties = Array.isArray(varietiesRes) ? varietiesRes : [];
        const validMarkets = Array.isArray(marketsRes) ? marketsRes : [];

        setTrendVarieties(nextVarieties);

        if (trendVariety && !nextVarieties.includes(trendVariety)) {
          setTrendVariety('');
          return;
        }

        setTrendMarkets(validMarkets);
        setTrendMarketId((prev) => {
          if (validMarkets.length === 0) return '';
          if (prev && validMarkets.some((m) => String(m.id) === String(prev))) {
            return String(prev);
          }
          return String(validMarkets[0].id);
        });
        setTrendFiltersSyncedKey(targetKey);
      } catch (err) {
        console.error('Failed to sync trend filter options:', err);
        if (active) {
          setTrendVarieties([]);
          setTrendMarkets([]);
          setTrendMarketId('');
          setTrendFiltersSyncedKey(targetKey);
        }
      }
    }
    syncTrendFilters();
    return () => {
      active = false;
    };
  }, [trendCropId, trendVariety]);

  // Fetch chronological price trends + arrivals once cascaded selectors are synchronized
  useEffect(() => {
    let active = true;
    const expectedKey = `${trendCropId}|${trendVariety}`;

    async function fetchTrends() {
      if (!trendCropId || trendFiltersSyncedKey !== expectedKey) return;

      if (!trendMarketId) {
        setTrendData([]);
        setTrendMeta({ hasArrivalData: false, arrivalsDataPoints: 0, totalDataPoints: 0 });
        setTrendError(null);
        setTrendLoading(false);
        return;
      }

      setTrendLoading(true);
      setTrendError(null);
      try {
        const res = await api.getPriceTrends({
          crop_id: trendCropId,
          market_id: trendMarketId,
          variety: trendVariety || undefined,
        });
        if (!active) return;

        const rawPoints = Array.isArray(res?.trends) ? res.trends : [];
        const formatted = rawPoints.map((pt) => {
          const arrivalVal =
            pt.arrival_qty_tonnes != null && !isNaN(pt.arrival_qty_tonnes)
              ? Math.round(Number(pt.arrival_qty_tonnes) * 10) / 10
              : null;
          return {
            date: pt.date ? pt.date.slice(5) : '',
            fullDate: pt.date,
            modalPrice: Math.round(Number(pt.modal_price) * 100) / 100,
            minPrice: pt.min_price != null ? Math.round(Number(pt.min_price) * 100) / 100 : null,
            maxPrice: pt.max_price != null ? Math.round(Number(pt.max_price) * 100) / 100 : null,
            arrivals: arrivalVal,
          };
        });

        const arrivalsCount =
          res?.arrivals_data_points != null
            ? res.arrivals_data_points
            : formatted.filter((pt) => pt.arrivals !== null).length;

        setTrendData(formatted);
        setTrendMeta({
          hasArrivalData: Boolean(res?.has_arrival_data || arrivalsCount > 0),
          arrivalsDataPoints: arrivalsCount,
          totalDataPoints: formatted.length,
        });
      } catch (err) {
        console.error('Failed to load trends & arrivals for analyst:', err);
        if (active) {
          setTrendData([]);
          setTrendMeta({ hasArrivalData: false, arrivalsDataPoints: 0, totalDataPoints: 0 });
          setTrendError(err.message || 'fetch_error');
        }
      } finally {
        if (active) setTrendLoading(false);
      }
    }

    fetchTrends();
    return () => {
      active = false;
    };
  }, [trendCropId, trendVariety, trendMarketId, trendFiltersSyncedKey]);

  // Overall platform statistics derived strictly from backend responses
  const platformStats = useMemo(() => {
    const categoriesFromCrops = new Set(crops.map((c) => c.category).filter(Boolean)).size;
    return {
      totalCrops: analystData?.active_crops_count ?? insightsSummary?.total_crops ?? crops.length,
      categoriesCount: analystData?.categories_count ?? categoriesFromCrops,
      totalMarkets: analystData?.active_markets_count ?? insightsSummary?.total_markets ?? 0,
      statesCount: analystData?.active_states_count ?? analystData?.state_aggregates?.length ?? 0,
      totalRecords: analystData?.total_price_records ?? insightsSummary?.total_price_records ?? 0,
      avgPrice: analystData?.average_modal_price ?? insightsSummary?.average_modal_price ?? null,
      activeModels: modelMetrics.length,
    };
  }, [crops, analystData, insightsSummary, modelMetrics]);

  // State aggregates strictly from /insights/analyst
  const stateAggregates = useMemo(() => {
    const list = analystData?.state_aggregates || [];
    return list.map((s) => ({
      state: s.state,
      avgPrice: Math.round(Number(s.avg_price)),
      marketsCount: s.markets_count,
      recordsCount: s.records_count,
    }));
  }, [analystData]);

  // Inter-mandi price differentials strictly from /insights/analyst
  const interMandiSpreads = useMemo(() => {
    return analystData?.inter_mandi_spreads || [];
  }, [analystData]);

  // Volatility & anomaly audit strictly from /insights/analyst
  const volatilityAudit = useMemo(() => {
    return analystData?.volatility_audit || [];
  }, [analystData]);

  // Filtered Model Metrics
  const filteredModels = useMemo(() => {
    if (!modelSearch.trim()) return modelMetrics;
    const q = modelSearch.toLowerCase().trim();
    return modelMetrics.filter(
      (m) =>
        m.crop_name?.toLowerCase().includes(q) ||
        m.market_name?.toLowerCase().includes(q) ||
        m.model_name?.toLowerCase().includes(q)
    );
  }, [modelMetrics, modelSearch]);

  // Real model summary stats using r2_score, mae, mape
  const modelStats = useMemo(() => {
    if (!modelMetrics.length) return { avgR2: '—', avgMae: '—', avgMape: '—' };
    const validR2 = modelMetrics.filter((m) => m.r2_score != null && !isNaN(m.r2_score));
    const validMae = modelMetrics.filter((m) => m.mae != null && !isNaN(m.mae));
    const validMape = modelMetrics.filter((m) => m.mape != null && !isNaN(m.mape));

    const avgR2 = validR2.length
      ? (validR2.reduce((acc, m) => acc + Number(m.r2_score), 0) / validR2.length).toFixed(3)
      : '—';
    const avgMae = validMae.length
      ? Math.round(validMae.reduce((acc, m) => acc + Number(m.mae), 0) / validMae.length)
      : '—';
    const avgMape = validMape.length
      ? (validMape.reduce((acc, m) => acc + Number(m.mape), 0) / validMape.length).toFixed(1)
      : '—';

    return { avgR2, avgMae, avgMape };
  }, [modelMetrics]);

  return (
    <div className="space-y-6 pb-12 animate-fadeIn">
      {/* Header & Role Switcher Banner */}
      <div className="bg-gradient-to-br from-slate-900 via-blue-950 to-slate-900 text-white rounded-3xl p-6 sm:p-8 shadow-md relative overflow-hidden">
        <div className="absolute top-0 right-0 w-80 h-80 bg-blue-500/10 rounded-full blur-3xl pointer-events-none" />
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6 relative z-10">
          <div className="space-y-2 max-w-3xl">
            <div className="inline-flex items-center gap-2 px-3 py-1 bg-blue-500/20 border border-blue-400/30 text-blue-300 rounded-full text-xs font-semibold">
              <BarChart3 className="w-3.5 h-3.5 text-blue-400" />
              <span>{t.analyst.badge}</span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-black tracking-tight text-white">
              {t.analyst.title}
            </h1>
            <p className="text-xs sm:text-sm text-blue-100/90 leading-relaxed">
              {t.analyst.subtitle}
            </p>
          </div>

          <div className="bg-white/10 backdrop-blur-md border border-white/20 p-4 rounded-2xl shrink-0 space-y-2 text-xs">
            <div className="flex items-center gap-2 text-blue-200 font-bold">
              <span>{user?.avatar || '📊'}</span>
              <span>{user?.name || 'Dr. Sunita Sharma'}</span>
            </div>
            <div className="text-[11px] text-blue-100/70">
              {user?.role || 'Market Analyst (Demo)'}
            </div>
            <button
              type="button"
              onClick={() => switchRole('farmer')}
              className="w-full mt-1 px-3 py-1.5 rounded-xl bg-blue-700/80 hover:bg-blue-600 text-white font-bold transition flex items-center justify-center gap-1.5"
            >
              <Sprout className="w-3.5 h-3.5 text-emerald-300" />
              <span>{language === 'hi' ? 'किसान दृश्य में बदलें' : 'Switch to Farmer View'}</span>
            </button>
          </div>
        </div>
      </div>

      {loadError && (
        <div className="bg-rose-50 border border-rose-200 text-rose-800 rounded-2xl p-4 text-xs flex items-center gap-2.5">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{t.analyst.loadError}</span>
        </div>
      )}

      {/* KPI Stats Cards Grid */}
      <div className="grid grid-cols-2 lg:grid-cols-5 gap-3 sm:gap-4">
        {/* Monitored Crops */}
        <div className="bg-white border border-slate-200/90 rounded-2xl p-4 shadow-2xs">
          <div className="flex items-center justify-between text-slate-400 mb-2">
            <span className="text-xs font-bold uppercase">{t.analyst.stats.totalCrops}</span>
            <Sprout className="w-4 h-4 text-emerald-600" />
          </div>
          <div className="text-2xl font-black text-slate-900">
            {loading ? '—' : formatNumber(platformStats.totalCrops)}
          </div>
          <div className="text-[11px] text-slate-500 font-medium mt-0.5">
            {language === 'hi'
              ? `${platformStats.categoriesCount} प्रमुख श्रेणियां`
              : `Across ${platformStats.categoriesCount} Categories`}
          </div>
        </div>

        {/* Active Markets */}
        <div className="bg-white border border-slate-200/90 rounded-2xl p-4 shadow-2xs">
          <div className="flex items-center justify-between text-slate-400 mb-2">
            <span className="text-xs font-bold uppercase">{t.analyst.stats.totalMarkets}</span>
            <Building2 className="w-4 h-4 text-blue-600" />
          </div>
          <div className="text-2xl font-black text-slate-900">
            {loading ? '—' : formatNumber(platformStats.totalMarkets)}
          </div>
          <div className="text-[11px] text-slate-500 font-medium mt-0.5">
            {language === 'hi'
              ? `${platformStats.statesCount} प्रमुख कृषि राज्य`
              : `Across ${platformStats.statesCount} Indian States`}
          </div>
        </div>

        {/* Ingested Records */}
        <div className="bg-white border border-slate-200/90 rounded-2xl p-4 shadow-2xs">
          <div className="flex items-center justify-between text-slate-400 mb-2">
            <span className="text-xs font-bold uppercase">{t.analyst.stats.totalRecords}</span>
            <Database className="w-4 h-4 text-indigo-600" />
          </div>
          <div className="text-2xl font-black text-slate-900">
            {loading ? '—' : formatNumber(platformStats.totalRecords)}
          </div>
          <div className="text-[11px] text-slate-500 font-medium mt-0.5">
            {language === 'hi' ? 'सत्यापित दैनिक नीलामियां' : 'Verified Daily Auctions'}
          </div>
        </div>

        {/* Platform Average Price */}
        <div className="bg-white border border-slate-200/90 rounded-2xl p-4 shadow-2xs">
          <div className="flex items-center justify-between text-slate-400 mb-2">
            <span className="text-xs font-bold uppercase">{t.analyst.stats.avgPrice}</span>
            <DollarSign className="w-4 h-4 text-emerald-600" />
          </div>
          <div className="text-2xl font-black text-slate-900">
            {platformStats.avgPrice != null ? formatCurrency(platformStats.avgPrice) : '—'}
          </div>
          <div className="text-[11px] text-slate-500 font-medium mt-0.5">
            {t.common.inrQuintal}
          </div>
        </div>

        {/* Active ML Models */}
        <div className="bg-white border border-slate-200/90 rounded-2xl p-4 shadow-2xs col-span-2 lg:col-span-1">
          <div className="flex items-center justify-between text-slate-400 mb-2">
            <span className="text-xs font-bold uppercase">{t.analyst.stats.activeModels}</span>
            <Cpu className="w-4 h-4 text-purple-600" />
          </div>
          <div className="text-2xl font-black text-slate-900">
            {loading ? '—' : formatNumber(platformStats.activeModels)}
          </div>
          <div className="text-[11px] text-purple-700 font-bold mt-0.5">
            {language === 'hi' ? `औसत R²: ${modelStats.avgR2}` : `Avg R²: ${modelStats.avgR2}`}
          </div>
        </div>
      </div>

      {/* Tabs Navigation Bar */}
      <div className="bg-white border border-slate-200/90 rounded-2xl p-1.5 flex flex-wrap gap-1 shadow-2xs">
        {[
          { id: 'overview', label: t.analyst.tabs.overview, icon: Layers },
          { id: 'spreads', label: t.analyst.tabs.spreads, icon: BarChart3 },
          { id: 'trends', label: t.analyst.tabs.trends, icon: TrendingUp },
          { id: 'volatility', label: t.analyst.tabs.volatility, icon: Activity },
          { id: 'models', label: t.analyst.tabs.models, icon: Cpu },
        ].map((tab) => {
          const Icon = tab.icon;
          const isActive = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActiveTab(tab.id)}
              className={`flex items-center gap-2 px-4 py-2 rounded-xl text-xs sm:text-sm font-bold transition min-h-[40px] ${
                isActive
                  ? 'bg-blue-800 text-white shadow-xs'
                  : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
              }`}
            >
              <Icon className="w-4 h-4" />
              <span>{tab.label}</span>
            </button>
          );
        })}
      </div>

      {/* TAB CONTENT 1: Executive Overview */}
      {activeTab === 'overview' && (
        <div className="space-y-6 animate-fadeIn">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Top Inter-Mandi Price Differentials (computed strictly from DB latest daily modal rates) */}
            <div className="bg-white border border-slate-200/90 rounded-3xl p-6 shadow-xs space-y-4">
              <div className="flex items-center justify-between pb-3 border-b border-slate-100">
                <h3 className="font-extrabold text-slate-900 text-base flex items-center gap-2">
                  <TrendingUp className="w-4 h-4 text-emerald-600" />
                  <span>
                    {language === 'hi' ? 'उच्च मूल्य प्रसार (मूल्य अंतर संकेत)' : 'Top Inter-Mandi Price Differentials'}
                  </span>
                </h3>
                <span className="text-[11px] font-bold text-slate-400 uppercase tracking-wider">
                  {language === 'hi' ? 'लाइव रिकॉर्ड्स' : 'Active Pairs'}
                </span>
              </div>

              {interMandiSpreads.length === 0 ? (
                <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200 text-xs text-slate-500 text-center">
                  {t.analyst.noSpreads}
                </div>
              ) : (
                <div className="space-y-3">
                  {interMandiSpreads.slice(0, 5).map((item) => (
                    <div
                      key={item.crop_id}
                      className="p-3.5 rounded-2xl border border-slate-200/80 bg-slate-50/60 hover:bg-slate-50 transition flex items-center justify-between text-xs"
                    >
                      <div>
                        <div className="font-extrabold text-slate-900 text-sm">{getCropName(item.crop_name)}</div>
                        <div className="text-[11px] text-slate-500 mt-0.5">
                          <span className="text-emerald-700 font-bold">{item.high_market_name}</span> ({formatCurrency(item.high_price)}) vs{' '}
                          <span className="text-slate-600 font-semibold">{item.low_market_name}</span> ({formatCurrency(item.low_price)})
                        </div>
                      </div>
                      <div className="text-right">
                        <div className="text-sm font-black text-emerald-700">+{formatCurrency(item.spread)}/Qtl</div>
                        <div className="text-[10px] text-slate-400 font-semibold">
                          {language === 'hi' ? 'सकल फैलाव' : 'Gross Spread'}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* AI Forecaster Accuracy Summary */}
            <div className="bg-white border border-slate-200/90 rounded-3xl p-6 shadow-xs space-y-4">
              <div className="flex items-center justify-between pb-3 border-b border-slate-100">
                <h3 className="font-extrabold text-slate-900 text-base flex items-center gap-2">
                  <Cpu className="w-4 h-4 text-purple-600" />
                  <span>
                    {language === 'hi' ? 'पूर्वानुमान मॉडल सटीकता स्थिति' : 'Forecaster Benchmark Summary'}
                  </span>
                </h3>
                <span className="text-[11px] font-bold text-emerald-800 bg-emerald-100 px-2 py-0.5 rounded-full">
                  {modelMetrics.length} {language === 'hi' ? 'सीरीज लाइव' : 'Series Live'}
                </span>
              </div>

              <div className="grid grid-cols-3 gap-3 text-center">
                <div className="p-3 rounded-2xl bg-purple-50/70 border border-purple-200">
                  <div className="text-lg font-black text-purple-900">{modelStats.avgR2}</div>
                  <div className="text-[11px] text-purple-700 font-bold mt-0.5">Mean R² Fit</div>
                </div>
                <div className="p-3 rounded-2xl bg-blue-50/70 border border-blue-200">
                  <div className="text-lg font-black text-blue-900">
                    {modelStats.avgMae !== '—' ? `₹${modelStats.avgMae}` : '—'}
                  </div>
                  <div className="text-[11px] text-blue-700 font-bold mt-0.5">Holdout MAE</div>
                </div>
                <div className="p-3 rounded-2xl bg-emerald-50/70 border border-emerald-200">
                  <div className="text-lg font-black text-emerald-900">
                    {modelStats.avgMape !== '—' ? `${modelStats.avgMape}%` : '—'}
                  </div>
                  <div className="text-[11px] text-emerald-700 font-bold mt-0.5">Holdout MAPE</div>
                </div>
              </div>

              <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200 space-y-2 text-xs text-slate-600">
                <div className="font-bold text-slate-800 flex items-center gap-1.5">
                  <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                  <span>{language === 'hi' ? 'सत्यापित कार्यप्रणाली' : 'Methodology & Rigor'}</span>
                </div>
                <p className="text-[11px] leading-relaxed">
                  {language === 'hi'
                    ? `सभी ${modelMetrics.length} फसल-मंडी मॉडल कालानुक्रमिक होल्डआउट विभाजन (chronological holdout) पर मूल्यांकित हैं। भविष्य का डेटा कभी प्रशिक्षण में लीक नहीं होता।`
                    : `All ${modelMetrics.length} time-series pipelines use temporal train-test splits ensuring zero future data leakage. Validated against baseline persistence models.`}
                </p>
              </div>

              <button
                type="button"
                onClick={() => setActiveTab('models')}
                className="w-full py-2.5 px-4 rounded-xl bg-slate-900 hover:bg-slate-800 text-white font-bold text-xs transition flex items-center justify-center gap-1.5"
              >
                <span>{language === 'hi' ? 'पूर्ण मॉडल रजिस्ट्री देखें' : 'Inspect Full Model Registry'}</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        </div>
      )}

      {/* TAB CONTENT 2: Cross-State & Mandi Price Spreads */}
      {activeTab === 'spreads' && (
        <div className="space-y-6 animate-fadeIn">
          <div className="bg-white border border-slate-200/90 rounded-3xl p-6 shadow-xs space-y-4">
            <div>
              <h3 className="font-extrabold text-slate-900 text-base">{t.analyst.spreads.title}</h3>
              <p className="text-xs text-slate-500 mt-0.5">{t.analyst.spreads.subtitle}</p>
            </div>

            {stateAggregates.length === 0 ? (
              <div className="h-64 flex items-center justify-center text-xs text-slate-500 bg-slate-50 rounded-2xl border border-slate-200">
                {t.analyst.noStateData}
              </div>
            ) : (
              <div className="h-72 w-full pt-4">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={stateAggregates} margin={{ top: 10, right: 20, left: 0, bottom: 25 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                    <XAxis dataKey="state" tick={{ fontSize: 11, fill: '#64748b' }} interval={0} angle={-15} textAnchor="end" />
                    <YAxis tick={{ fontSize: 11, fill: '#64748b' }} unit=" ₹" />
                    <Tooltip
                      formatter={(val, _name, item) => [
                        `₹${Number(val).toLocaleString()}/Qtl (${item?.payload?.marketsCount || 0} mandis, ${item?.payload?.recordsCount || 0} recs)`,
                        t.analyst.spreads.stateSpread,
                      ]}
                      contentStyle={{ backgroundColor: '#0f172a', borderRadius: '12px', color: '#fff', fontSize: '12px' }}
                    />
                    <Bar dataKey="avgPrice" fill="#1e40af" radius={[8, 8, 0, 0]} name={t.analyst.spreads.stateSpread} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB CONTENT 3: Historical Trends vs Arrivals */}
      {activeTab === 'trends' && (
        <div className="space-y-6 animate-fadeIn">
          <div className="bg-white border border-slate-200/90 rounded-3xl p-6 shadow-xs space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-slate-100">
              <div>
                <h3 className="font-extrabold text-slate-900 text-base">{t.analyst.trends.title}</h3>
                <p className="text-xs text-slate-500 mt-0.5">{t.analyst.trends.subtitle}</p>
              </div>

              {/* Dynamic Cascaded Selectors: Commodity -> Variety -> Compatible Mandi */}
              <div className="flex flex-wrap items-center gap-2">
                <select
                  aria-label="Trend Commodity"
                  value={trendCropId}
                  onChange={(e) => {
                    setTrendCropId(e.target.value);
                    setTrendVariety('');
                  }}
                  className="px-3 py-1.5 bg-slate-50 border border-slate-300 rounded-xl text-xs font-bold text-slate-800"
                >
                  {crops.map((c) => (
                    <option key={c.id} value={c.id}>
                      {getCropName(c.name)}
                    </option>
                  ))}
                </select>

                <select
                  aria-label="Trend Variety"
                  value={trendVariety}
                  onChange={(e) => setTrendVariety(e.target.value)}
                  className="px-3 py-1.5 bg-slate-50 border border-slate-300 rounded-xl text-xs font-bold text-slate-800"
                >
                  <option value="">{t.analyst.trends.allVarieties}</option>
                  {trendVarieties.map((v) => (
                    <option key={v} value={v}>
                      {v}
                    </option>
                  ))}
                </select>

                <select
                  aria-label="Trend Mandi"
                  value={trendMarketId}
                  onChange={(e) => setTrendMarketId(e.target.value)}
                  disabled={trendMarkets.length === 0}
                  className="px-3 py-1.5 bg-slate-50 border border-slate-300 rounded-xl text-xs font-bold text-slate-800 disabled:opacity-60"
                >
                  {trendMarkets.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.name} ({m.state})
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {/* Missing or partial arrival notices (honest data availability indicators) */}
            {!trendLoading && !trendError && trendData.length > 0 && !trendMeta.hasArrivalData && (
              <div className="p-3 bg-amber-50 border border-amber-200 rounded-2xl text-xs text-amber-900 flex items-center gap-2">
                <AlertCircle className="w-4 h-4 text-amber-600 shrink-0" />
                <span>{t.analyst.trends.noArrivalData}</span>
              </div>
            )}

            {!trendLoading &&
              !trendError &&
              trendData.length > 0 &&
              trendMeta.hasArrivalData &&
              trendMeta.arrivalsDataPoints < trendMeta.totalDataPoints && (
                <div className="p-3 bg-slate-50 border border-slate-200 rounded-2xl text-xs text-slate-700 flex items-center gap-2">
                  <AlertCircle className="w-4 h-4 text-blue-600 shrink-0" />
                  <span>
                    {t.analyst.trends.partialArrivalData
                      .replace('{available}', trendMeta.arrivalsDataPoints)
                      .replace('{total}', trendMeta.totalDataPoints)}
                  </span>
                </div>
              )}

            {/* Dual-Axis Trend vs Arrivals Chart */}
            <div className="h-80 w-full pt-4">
              {trendLoading ? (
                <div className="h-full flex items-center justify-center text-xs text-slate-400">
                  <RefreshCw className="w-5 h-5 animate-spin mr-2" />
                  <span>{t.analyst.trends.loadingSeries}</span>
                </div>
              ) : trendError ? (
                <div className="h-full flex items-center justify-center text-xs text-rose-600 bg-rose-50/50 rounded-2xl border border-rose-200 px-4 text-center">
                  <AlertCircle className="w-4 h-4 mr-2 shrink-0" />
                  <span>{t.analyst.trends.fetchError}</span>
                </div>
              ) : trendData.length === 0 ? (
                <div className="h-full flex items-center justify-center text-xs text-slate-400 bg-slate-50 rounded-2xl border border-slate-200 px-4 text-center">
                  {t.analyst.trends.noSeriesData}
                </div>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart data={trendData} margin={{ top: 10, right: 30, left: 10, bottom: 20 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                    <XAxis dataKey="date" tick={{ fontSize: 11, fill: '#64748b' }} minTickGap={24} />
                    <YAxis yAxisId="price" orientation="left" tick={{ fontSize: 11, fill: '#64748b' }} unit=" ₹" />
                    {trendMeta.hasArrivalData && (
                      <YAxis yAxisId="arrivals" orientation="right" tick={{ fontSize: 11, fill: '#94a3b8' }} unit=" T" />
                    )}
                    <Tooltip
                      labelFormatter={(_label, payload) => {
                        const fullDate = payload?.[0]?.payload?.fullDate;
                        return fullDate ? formatDate(fullDate, language) : _label;
                      }}
                      formatter={(val, name) => {
                        if (val == null) return ['—', name];
                        if (String(name).includes('Tonnes') || String(name).includes('टन')) {
                          return [`${val} T`, name];
                        }
                        return [`₹${Number(val).toLocaleString()}/Qtl`, name];
                      }}
                      contentStyle={{ backgroundColor: '#0f172a', borderRadius: '12px', color: '#fff', fontSize: '12px' }}
                    />
                    <Legend wrapperStyle={{ fontSize: '12px', paddingTop: '10px' }} />
                    {trendMeta.hasArrivalData && (
                      <Bar
                        yAxisId="arrivals"
                        dataKey="arrivals"
                        fill="#cbd5e1"
                        name={language === 'hi' ? 'दैनिक आवक (टन)' : 'Daily Arrivals (Tonnes)'}
                        radius={[4, 4, 0, 0]}
                      />
                    )}
                    <Line
                      yAxisId="price"
                      type="monotone"
                      dataKey="modalPrice"
                      stroke="#047857"
                      strokeWidth={2.5}
                      dot={trendData.length <= 60 ? { r: 3 } : false}
                      name={language === 'hi' ? 'मोडल भाव (₹/क्विंटल)' : 'Modal Price (₹/Qtl)'}
                    />
                  </ComposedChart>
                </ResponsiveContainer>
              )}
            </div>
          </div>
        </div>
      )}

      {/* TAB CONTENT 4: Volatility & Anomalies */}
      {activeTab === 'volatility' && (
        <div className="space-y-6 animate-fadeIn">
          <div className="bg-white border border-slate-200/90 rounded-3xl p-6 shadow-xs space-y-4">
            <div>
              <h3 className="font-extrabold text-slate-900 text-base">{t.analyst.volatility.title}</h3>
              <p className="text-xs text-slate-500 mt-0.5">{t.analyst.volatility.subtitle}</p>
            </div>

            {volatilityAudit.length === 0 ? (
              <div className="p-6 rounded-2xl bg-slate-50 border border-slate-200 text-xs text-slate-500 text-center">
                {t.analyst.volatility.empty}
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs text-slate-700">
                  <thead className="bg-slate-50 border-b border-slate-200 text-slate-400 uppercase font-bold">
                    <tr>
                      <th className="px-4 py-3">{t.common.commodity}</th>
                      <th className="px-4 py-3">{t.common.market}</th>
                      <th className="px-4 py-3 text-right">{t.analyst.volatility.cvPercent}</th>
                      <th className="px-4 py-3 text-right">{t.insights.riskCards.stdDev}</th>
                      <th className="px-4 py-3 text-right">{t.analyst.volatility.anomalyCount}</th>
                      <th className="px-4 py-3 text-center">{language === 'hi' ? 'जोखिम श्रेणी' : 'Risk Tier'}</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {volatilityAudit.slice(0, 25).map((row) => {
                      const tier = row.risk_level;
                      return (
                        <tr key={`${row.crop_id}-${row.market_id}`} className="hover:bg-slate-50 transition">
                          <td className="px-4 py-3 font-bold text-slate-900">{getCropName(row.crop_name)}</td>
                          <td className="px-4 py-3 font-semibold text-slate-600">
                            {row.market_name}
                            {row.market_state ? ` (${row.market_state})` : ''}
                          </td>
                          <td className="px-4 py-3 text-right font-black text-slate-900">
                            {row.volatility_cv_pct != null ? `${row.volatility_cv_pct.toFixed(2)}%` : '—'}
                          </td>
                          <td className="px-4 py-3 text-right text-slate-500">
                            {row.std_dev_price != null ? `±₹${Math.round(row.std_dev_price)}` : '—'}
                          </td>
                          <td className="px-4 py-3 text-right font-semibold text-slate-700">
                            {row.anomaly_status === 'insufficient_baseline'
                              ? (language === 'hi' ? 'अपर्याप्त डेटा' : 'Insufficient')
                              : row.anomalies_count}
                          </td>
                          <td className="px-4 py-3 text-center">
                            <span
                              className={`px-2 py-0.5 rounded-full text-[10px] font-black uppercase ${
                                tier === 'HIGH'
                                  ? 'bg-rose-100 text-rose-800'
                                  : tier === 'MODERATE'
                                  ? 'bg-amber-100 text-amber-800'
                                  : tier === 'LOW'
                                  ? 'bg-emerald-100 text-emerald-800'
                                  : 'bg-slate-100 text-slate-600'
                              }`}
                            >
                              {tier === 'HIGH'
                                ? (language === 'hi' ? 'उच्च अस्थिरता' : 'High')
                                : tier === 'MODERATE'
                                ? (language === 'hi' ? 'मध्यम' : 'Moderate')
                                : tier === 'LOW'
                                ? (language === 'hi' ? 'स्थिर' : 'Stable')
                                : (language === 'hi' ? 'सीमित डेटा' : 'Limited Data')}
                            </span>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
            {volatilityAudit.length > 25 && (
              <div className="text-center text-xs text-slate-400 pt-2">
                Showing top 25 of {volatilityAudit.length} evaluated commodity–mandi series ordered by 30-day volatility.
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB CONTENT 5: ML Model Evaluation Registry */}
      {activeTab === 'models' && (
        <div className="space-y-6 animate-fadeIn">
          <div className="bg-white border border-slate-200/90 rounded-3xl p-6 shadow-xs space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-slate-100">
              <div>
                <h3 className="font-extrabold text-slate-900 text-base">{t.analyst.models.title}</h3>
                <p className="text-xs text-slate-500 mt-0.5">{t.analyst.models.subtitle}</p>
              </div>

              {/* Search Filter Input */}
              <div className="relative w-full sm:w-72">
                <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                <input
                  type="text"
                  placeholder={t.analyst.models.searchPlaceholder}
                  value={modelSearch}
                  onChange={(e) => setModelSearch(e.target.value)}
                  className="w-full pl-9 pr-3.5 py-2 bg-slate-50 border border-slate-300 rounded-xl text-xs font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-700 min-h-[38px]"
                />
              </div>
            </div>

            {/* Model Evaluation Table */}
            {filteredModels.length === 0 ? (
              <div className="p-6 rounded-2xl bg-slate-50 border border-slate-200 text-xs text-slate-500 text-center">
                {t.analyst.models.noMatches}
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs text-slate-700">
                  <thead className="bg-slate-50 border-b border-slate-200 text-slate-400 uppercase font-bold">
                    <tr>
                      <th className="px-4 py-3">{t.analyst.models.series}</th>
                      <th className="px-4 py-3">{t.analyst.models.algorithm}</th>
                      <th className="px-4 py-3 text-right">{t.analyst.models.r2}</th>
                      <th className="px-4 py-3 text-right">{t.analyst.models.mae}</th>
                      <th className="px-4 py-3 text-right">{t.analyst.models.rmse}</th>
                      <th className="px-4 py-3 text-right">{t.analyst.models.mape}</th>
                      <th className="px-4 py-3 text-center">{t.analyst.models.samples}</th>
                      <th className="px-4 py-3 text-center">{t.analyst.models.status}</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {filteredModels.slice(0, 30).map((m, idx) => {
                      const r2Num = m.r2_score != null ? Number(m.r2_score) : null;
                      const r2Val = r2Num != null && !isNaN(r2Num) ? r2Num.toFixed(3) : 'N/A';
                      const r2Color =
                        r2Num != null && r2Num >= 0.7
                          ? 'text-emerald-700 font-black'
                          : r2Num != null && r2Num >= 0.5
                          ? 'text-blue-700 font-bold'
                          : 'text-amber-700 font-semibold';

                      return (
                        <tr key={m.id || idx} className="hover:bg-slate-50 transition">
                          <td className="px-4 py-3">
                            <div className="font-extrabold text-slate-900">{getCropName(m.crop_name)}</div>
                            <div className="text-[11px] text-slate-500">{m.market_name}</div>
                          </td>
                          <td className="px-4 py-3">
                            <span className="font-semibold text-slate-700">
                              {m.model_name || (language === 'hi' ? 'एआई टाइम-सीरीज मॉडल' : 'AI Time-Series Forecaster')}
                            </span>
                          </td>
                          <td className={`px-4 py-3 text-right ${r2Color}`}>{r2Val}</td>
                          <td className="px-4 py-3 text-right font-bold text-slate-800">
                            {m.mae != null ? `₹${Math.round(m.mae)}` : '—'}
                          </td>
                          <td className="px-4 py-3 text-right text-slate-600">
                            {m.rmse != null ? `₹${Math.round(m.rmse)}` : '—'}
                          </td>
                          <td className="px-4 py-3 text-right font-black text-slate-900">
                            {m.mape != null ? `${Number(m.mape).toFixed(1)}%` : '—'}
                          </td>
                          <td className="px-4 py-3 text-center text-[11px] text-slate-500">
                            {m.train_samples != null && m.test_samples != null
                              ? `${m.train_samples} / ${m.test_samples}`
                              : '—'}
                          </td>
                          <td className="px-4 py-3 text-center">
                            <span className="px-2 py-0.5 rounded-full text-[10px] font-black bg-emerald-100 text-emerald-800">
                              Active
                            </span>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
            {filteredModels.length > 30 && (
              <div className="text-center text-xs text-slate-400 pt-2">
                Showing top 30 of {filteredModels.length} trained series. Use search bar to filter.
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
