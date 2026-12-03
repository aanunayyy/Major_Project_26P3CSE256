import React, { useState, useEffect } from 'react';
import { useOutletContext, Link } from 'react-router-dom';
import {
  Sprout,
  Store,
  Calendar,
  Sparkles,
  TrendingUp,
  AlertCircle,
  ArrowRight,
  ShieldCheck,
  CheckCircle2,
  RefreshCw,
  Scale,
  LineChart,
  DollarSign,
  AlertTriangle,
  Info,
} from 'lucide-react';
import { api } from '../services/api';
import { useLanguage } from '../context/LanguageContext';
import StatCard from '../components/StatCard';
import PriceChart from '../components/PriceChart';
import EmptyState from '../components/EmptyState';
import VoiceAssistantCard from '../components/VoiceAssistantCard';

export default function Dashboard() {
  const { t, language, getCropName, formatCurrency, formatDate, formatNumber } = useLanguage();
  const { openVoiceModal } = useOutletContext();

  const [crops, setCrops] = useState([]);
  const [markets, setMarkets] = useState([]);
  const [marketsCropId, setMarketsCropId] = useState('');
  const [summary, setSummary] = useState(null);
  const [trendData, setTrendData] = useState([]);
  const [forecasts, setForecasts] = useState([]);
  const [comparisonData, setComparisonData] = useState(null);
  const [anomalies, setAnomalies] = useState(null);
  const [riskData, setRiskData] = useState(null);

  const [loading, setLoading] = useState(true);
  const [seriesLoading, setSeriesLoading] = useState(false);
  const [error, setError] = useState(null);

  // Filter Selectors
  const [selectedCropId, setSelectedCropId] = useState('');
  const [selectedMarketId, setSelectedMarketId] = useState('');
  const [forecastHorizon, setForecastHorizon] = useState('7');

  // 1. Initial metadata loading (commodities & platform summary)
  useEffect(() => {
    async function initDashboard() {
      setLoading(true);
      setError(null);
      try {
        const [cropsRes, summaryRes] = await Promise.all([
          api.getCrops(),
          api.getInsightsSummary(),
        ]);
        setCrops(cropsRes);
        setSummary(summaryRes);

        if (cropsRes.length > 0) {
          setSelectedCropId(String(cropsRes[0].id));
        }
      } catch (err) {
        console.error('Failed to load initial metadata:', err);
        setError(t.common.error);
      } finally {
        setLoading(false);
      }
    }
    initDashboard();
  }, [t.common.error]);

  // 2. Populate mandis that have genuine records for the selected commodity
  useEffect(() => {
    let cancelled = false;
    async function loadMarketsForCrop() {
      if (!selectedCropId) return;
      try {
        const validMarkets = await api.getMarkets({ crop_id: selectedCropId });
        if (cancelled) return;
        setMarkets(validMarkets);
        setMarketsCropId(String(selectedCropId));
        setSelectedMarketId((prev) => {
          if (prev && validMarkets.some((m) => String(m.id) === String(prev))) {
            return String(prev);
          }
          return validMarkets.length > 0 ? String(validMarkets[0].id) : '';
        });
      } catch (err) {
        if (!cancelled) {
          console.error('Failed to load mandis for crop:', err);
          setMarkets([]);
          setMarketsCropId(String(selectedCropId));
          setSelectedMarketId('');
        }
      }
    }
    loadMarketsForCrop();
    return () => {
      cancelled = true;
    };
  }, [selectedCropId]);

  // 3. Load series, forecasts, comparison, risk, and anomalies when filters are aligned
  useEffect(() => {
    let cancelled = false;
    async function loadSeriesData() {
      if (!selectedCropId || String(marketsCropId) !== String(selectedCropId)) return;
      setSeriesLoading(true);
      try {
        if (!selectedMarketId) {
          const [trendsRes, compareRes] = await Promise.all([
            api.getPriceTrends({ crop_id: selectedCropId }).catch(() => ({ trends: [] })),
            api.compareMarkets({
              crop_id: selectedCropId,
              quantity_quintals: 15.0,
            }).catch(() => null),
          ]);
          if (cancelled) return;
          setTrendData(trendsRes?.trends || []);
          setForecasts([]);
          setComparisonData(compareRes);
          setAnomalies(null);
          setRiskData(null);
          return;
        }

        const [trendsRes, forecastRes, compareRes, anomRes, riskRes] = await Promise.all([
          api.getPriceTrends({
            crop_id: selectedCropId,
            market_id: selectedMarketId,
          }).catch(() => ({ trends: [] })),
          api.getForecast(selectedCropId, selectedMarketId, parseInt(forecastHorizon, 10))
            .then((res) => res.forecasts || [])
            .catch(() => []),
          api.compareMarkets({
            crop_id: selectedCropId,
            origin_market_id: selectedMarketId,
            quantity_quintals: 15.0,
          }).catch(() => null),
          api.getPriceAnomalies(selectedCropId, selectedMarketId).catch(() => null),
          api.getMarketRisk(selectedCropId, selectedMarketId).catch(() => null),
        ]);

        if (cancelled) return;
        setTrendData(trendsRes?.trends || []);
        setForecasts(forecastRes);
        setComparisonData(compareRes);
        setAnomalies(anomRes);
        setRiskData(riskRes);
      } catch (err) {
        if (!cancelled) {
          console.error('Failed to load series data:', err);
        }
      } finally {
        if (!cancelled) {
          setSeriesLoading(false);
        }
      }
    }
    loadSeriesData();
    return () => {
      cancelled = true;
    };
  }, [selectedCropId, selectedMarketId, marketsCropId, forecastHorizon]);

  const selectedCrop = crops.find((c) => String(c.id) === String(selectedCropId));
  const selectedMarket = markets.find((m) => String(m.id) === String(selectedMarketId));

  // Compute latest price metric from trendData
  const latestTrendPoint = trendData.length > 0 ? trendData[trendData.length - 1] : null;
  const previousTrendPoint = trendData.length > 1 ? trendData[trendData.length - 2] : null;

  let priceDiff = 0;
  if (latestTrendPoint && previousTrendPoint) {
    priceDiff = latestTrendPoint.modal_price - previousTrendPoint.modal_price;
  }

  return (
    <div className="space-y-8">
      {/* 1. Welcome & Primary Farmer Quick Action Bar */}
      <div className="bg-white border border-slate-200/80 rounded-3xl p-6 sm:p-8 shadow-2xs">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6">
          <div className="space-y-1.5 max-w-2xl">
            <div className="inline-flex items-center gap-1.5 px-3 py-1 bg-emerald-50 border border-emerald-200/80 text-emerald-900 text-xs font-bold rounded-full">
              <Sprout className="w-3.5 h-3.5 text-emerald-700" />
              <span>{t.dashboard.badge}</span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-black text-slate-900 tracking-tight">
              {t.dashboard.welcomeTitle}
            </h1>
            <p className="text-sm text-slate-600 leading-relaxed">
              {t.dashboard.welcomeSubtitle}
            </p>
          </div>

          {/* Quick Action Navigation Buttons (min 44px touch targets) */}
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5 shrink-0">
            <Link
              to="/prices"
              className="flex items-center justify-center gap-2 px-4 py-3 bg-emerald-800 hover:bg-emerald-900 text-white rounded-xl text-xs sm:text-sm font-bold shadow-xs transition active:scale-95 min-h-[44px]"
            >
              <Sprout className="w-4 h-4 text-emerald-300" />
              <span>{t.dashboard.quickActions.prices}</span>
            </Link>

            <Link
              to="/markets"
              className="flex items-center justify-center gap-2 px-4 py-3 bg-slate-900 hover:bg-slate-800 text-white rounded-xl text-xs sm:text-sm font-bold shadow-xs transition active:scale-95 min-h-[44px]"
            >
              <Scale className="w-4 h-4 text-emerald-400" />
              <span>{t.dashboard.quickActions.compare}</span>
            </Link>

            <Link
              to="/forecasts"
              className="col-span-2 sm:col-span-1 flex items-center justify-center gap-2 px-4 py-3 bg-emerald-50 hover:bg-emerald-100 text-emerald-900 border border-emerald-200 rounded-xl text-xs sm:text-sm font-bold shadow-2xs transition active:scale-95 min-h-[44px]"
            >
              <LineChart className="w-4 h-4 text-emerald-700" />
              <span>{t.dashboard.quickActions.forecasts}</span>
            </Link>
          </div>
        </div>
      </div>

      {/* 2. Interactive Kisan Voice & Query Assistant Panel (Phase 6) */}
      <section aria-label="Farmer Voice Assistant" id="voice-assistant-section">
        <VoiceAssistantCard isModal={false} />
      </section>

      {/* Error Banner */}
      {error && (
        <div className="bg-red-50 border border-red-200 text-red-900 p-4 rounded-2xl text-sm flex items-start gap-3">
          <AlertCircle className="w-5 h-5 text-red-600 shrink-0 mt-0.5" />
          <div>
            <div className="font-bold">{t.common.errorTitle}</div>
            <p className="text-xs text-red-700 mt-0.5">{error}</p>
          </div>
        </div>
      )}

      {/* 2. Farmer Filter Bar: Crop & Mandi Selectors */}
      <div className="bg-white border border-slate-200/80 rounded-3xl p-6 shadow-2xs space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-3 border-b border-slate-100">
          <div>
            <h2 className="text-sm font-bold uppercase tracking-wider text-slate-800 flex items-center gap-2">
              <Store className="w-4 h-4 text-emerald-700" />
              {t.dashboard.filterBar.commodityLabel} & {t.dashboard.filterBar.mandiLabel}
            </h2>
            <p className="text-xs text-slate-500">
              {t.chart.headerSubtitle}
            </p>
          </div>
          <span className="text-xs font-semibold text-emerald-800 bg-emerald-50 px-2.5 py-1 rounded-lg border border-emerald-200/60 self-start sm:self-auto">
            {summary ? `${formatNumber(summary.total_price_records)} ${language === 'hi' ? 'रिकॉर्ड उपलब्ध' : 'Observations Loaded'}` : t.common.verifiedBadge}
          </span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {/* Commodity Dropdown */}
          <div>
            <label className="block text-xs font-bold text-slate-700 uppercase mb-1.5">
              {t.dashboard.filterBar.commodityLabel}:
            </label>
            <select
              value={selectedCropId}
              onChange={(e) => setSelectedCropId(e.target.value)}
              className="w-full px-3.5 py-2.5 bg-slate-50 border border-slate-300 rounded-xl text-sm font-bold text-slate-900 focus:outline-none focus:ring-2 focus:ring-emerald-600 min-h-[44px]"
            >
              {crops.map((c) => (
                <option key={c.id} value={c.id}>
                  {getCropName(c.name)} {c.category ? `— ${c.category}` : ''}
                </option>
              ))}
            </select>
          </div>

          {/* Mandi Dropdown */}
          <div>
            <label className="block text-xs font-bold text-slate-700 uppercase mb-1.5">
              {t.dashboard.filterBar.mandiLabel}:
            </label>
            <select
              value={selectedMarketId}
              onChange={(e) => setSelectedMarketId(e.target.value)}
              className="w-full px-3.5 py-2.5 bg-slate-50 border border-slate-300 rounded-xl text-sm font-bold text-slate-900 focus:outline-none focus:ring-2 focus:ring-emerald-600 min-h-[44px]"
            >
              {markets.length === 0 ? (
                <option value="">{t.common.emptyRecords}</option>
              ) : (
                markets.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.name} ({m.district}, {m.state})
                  </option>
                ))
              )}
            </select>
          </div>

          {/* Forecast Horizon */}
          <div>
            <label className="block text-xs font-bold text-slate-700 uppercase mb-1.5">
              {t.forecasts.selectHorizon}:
            </label>
            <select
              value={forecastHorizon}
              onChange={(e) => setForecastHorizon(e.target.value)}
              className="w-full px-3.5 py-2.5 bg-slate-50 border border-slate-300 rounded-xl text-sm font-bold text-slate-900 focus:outline-none focus:ring-2 focus:ring-emerald-600 min-h-[44px]"
            >
              <option value="7">{t.forecasts.horizon7}</option>
              <option value="14">{t.forecasts.horizon14}</option>
            </select>
          </div>
        </div>
      </div>

      {/* 3. Market Overview KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          title={t.dashboard.stats.latestPrice}
          value={latestTrendPoint ? formatCurrency(latestTrendPoint.modal_price) : '—'}
          subtitle={latestTrendPoint ? `${t.common.date}: ${formatDate(latestTrendPoint.date || latestTrendPoint.observation_date, language)}` : t.common.emptyRecords}
          badgeText={t.common.inrQuintal}
          icon={DollarSign}
          colorScheme="emerald"
        />

        <StatCard
          title={t.dashboard.stats.avgModalPrice}
          value={summary ? formatCurrency(summary.average_modal_price) : '—'}
          subtitle={`${formatNumber(summary?.total_crops || 0)} ${t.common.allCrops}`}
          badgeText={t.common.inrQuintal}
          icon={TrendingUp}
          colorScheme="emerald"
        />

        <StatCard
          title={t.dashboard.stats.trackedMandis}
          value={summary ? `${formatNumber(summary.total_markets)}` : '—'}
          subtitle={language === 'hi' ? 'पंजीकृत सक्रिय मंडियां' : 'Registered APMC Markets'}
          badgeText={t.common.verifiedBadge}
          icon={Scale}
          colorScheme="blue"
        />

        <StatCard
          title={forecastHorizon === '14' ? t.forecasts.horizon14 : t.forecasts.horizon7}
          value={forecasts.length > 0 ? formatCurrency(forecasts[forecasts.length - 1].predicted_modal_price) : '—'}
          subtitle={forecasts.length > 0 ? `${t.forecasts.scheduleTable.date}: ${formatDate(forecasts[forecasts.length - 1].forecast_date, language)}` : t.common.emptyRecords}
          badgeText={forecasts.length > 0 ? 'ML Active' : t.common.emptyRecords}
          icon={Sparkles}
          colorScheme="purple"
        />
      </div>

      {/* 4. Interactive Price Trends & Predictive Forecast Chart */}
      <PriceChart
        data={trendData}
        forecastData={forecasts}
        cropName={selectedCrop ? selectedCrop.name : ''}
        marketName={selectedMarket ? selectedMarket.name : ''}
        hasSelection={Boolean(selectedCropId)}
      />

      {/* 5. Inter-Mandi Decision Support & Spatial Opportunity Section */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left Column (2 spans): Optimal Mandi Opportunity */}
        <div className="lg:col-span-2 bg-white border border-slate-200/80 rounded-3xl p-6 sm:p-7 shadow-2xs space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-3 border-b border-slate-100">
            <div>
              <h3 className="text-base font-black text-slate-900 flex items-center gap-2">
                <Scale className="w-5 h-5 text-emerald-800" />
                {t.dashboard.recommendation.title}
              </h3>
              <p className="text-xs text-slate-500">
                {t.comparison.subtitle}
              </p>
            </div>
            <Link
              to="/markets"
              className="inline-flex items-center gap-1.5 text-xs font-bold text-emerald-800 hover:text-emerald-900 bg-emerald-50 px-3 py-1.5 rounded-xl border border-emerald-200/80 transition min-h-[44px]"
            >
              <span>{t.dashboard.recommendation.compareAllBtn}</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>

          {comparisonData && comparisonData.recommendations.length > 0 ? (
            <div className="space-y-4">
              {/* Executive Recommendation Highlight Card */}
              <div className="p-4 sm:p-5 rounded-2xl bg-emerald-50/70 border border-emerald-200 space-y-2">
                <div className="flex items-center justify-between flex-wrap gap-2">
                  <span className="text-xs font-extrabold text-emerald-900 uppercase tracking-wider flex items-center gap-1.5">
                    <CheckCircle2 className="w-4 h-4 text-emerald-700" />
                    {t.dashboard.recommendation.recommendedMandi}: {comparisonData.best_market_by_net_return}
                  </span>
                  <span className="text-xs font-black px-2.5 py-0.5 rounded-full bg-emerald-800 text-white">
                    {t.comparison.table.opportunityScore}: {comparisonData.recommendations[0].opportunity_score} / 100
                  </span>
                </div>
                <p className="text-xs sm:text-sm text-emerald-950 font-medium leading-relaxed">
                  {language === 'hi'
                    ? `${comparisonData.best_market_by_net_return} में बेचने पर 15 क्विंटल फसल के लिए अनुमानित शुद्ध कमाई ${formatCurrency(comparisonData.recommendations[0].estimated_net_return)} प्राप्त होगी।`
                    : comparisonData.executive_summary}
                </p>
                <div className="pt-2 flex flex-wrap items-center gap-4 text-xs font-semibold text-emerald-900 border-t border-emerald-200/60">
                  <span>{t.comparison.table.price}: {formatCurrency(comparisonData.recommendations[0].latest_actual_price)}/Qtl</span>
                  <span>{t.comparison.table.transportCost}: -{formatCurrency(comparisonData.recommendations[0].estimated_transport_cost)}</span>
                  <span className="font-extrabold text-emerald-800">
                    {t.comparison.table.netReturn}: {formatCurrency(comparisonData.recommendations[0].estimated_net_return)}
                  </span>
                </div>
              </div>

              {/* Top 3 Candidate Mandis Preview Table */}
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs text-slate-700">
                  <thead className="bg-slate-50 text-[11px] font-bold uppercase text-slate-500 border-b border-slate-200">
                    <tr>
                      <th className="py-2.5 px-3">{t.comparison.table.mandi}</th>
                      <th className="py-2.5 px-3 text-right">{t.comparison.table.price}</th>
                      <th className="py-2.5 px-3 text-right">{t.comparison.table.transportCost}</th>
                      <th className="py-2.5 px-3 text-right">{t.comparison.table.netReturn}</th>
                      <th className="py-2.5 px-3 text-center">{t.comparison.table.opportunityScore}</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {comparisonData.recommendations.slice(0, 3).map((rec) => (
                      <tr key={rec.market_id} className="hover:bg-slate-50/70 transition">
                        <td className="py-3 px-3 font-bold text-slate-900">
                          #{rec.rank} {rec.market_name} ({rec.state})
                        </td>
                        <td className="py-3 px-3 text-right font-semibold text-slate-800">
                          {formatCurrency(rec.latest_actual_price)}
                        </td>
                        <td className="py-3 px-3 text-right text-red-600 font-medium">
                          -{formatCurrency(rec.estimated_transport_cost)}
                        </td>
                        <td className="py-3 px-3 text-right font-black text-emerald-800">
                          {formatCurrency(rec.estimated_net_return)}
                        </td>
                        <td className="py-3 px-3 text-center">
                          <span className="px-2 py-0.5 rounded-md font-bold text-[11px] bg-emerald-100 text-emerald-900">
                            {rec.opportunity_score}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ) : (
            <EmptyState
              title={markets.length === 0 ? t.common.emptyRecords : t.dashboard.recommendation.noOpportunity}
              description={t.common.emptyDesc}
              icon={Scale}
            />
          )}
        </div>

        {/* Right Column (1 span): Market Risk & Price Anomaly Alert */}
        <div className="bg-white border border-slate-200/80 rounded-3xl p-6 sm:p-7 shadow-2xs space-y-4 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between pb-3 border-b border-slate-100">
              <h3 className="text-base font-black text-slate-900 flex items-center gap-2">
                <AlertTriangle className="w-5 h-5 text-amber-600" />
                {t.dashboard.anomaly.title}
              </h3>
              <span className="text-[10px] font-extrabold uppercase px-2 py-0.5 rounded bg-slate-100 text-slate-700">
                {t.dashboard.anomaly.badge}
              </span>
            </div>

            <div className="mt-4 space-y-3.5 text-xs">
              {/* Volatility Indicator */}
              <div className="p-3.5 rounded-2xl bg-slate-50 border border-slate-200 space-y-1">
                <span className="font-bold text-slate-800">{t.insights.riskCards.volatility}:</span>
                <p className="text-slate-600">
                  {riskData?.volatility_label
                    ? riskData.volatility_label
                    : t.common.emptyRecords}
                </p>
              </div>

              {/* Anomaly Audit Preview */}
              <div className="p-3.5 rounded-2xl bg-amber-50/60 border border-amber-200/80 space-y-1.5">
                <div className="flex items-center gap-1.5 font-bold text-amber-900">
                  <Info className="w-4 h-4 text-amber-700 shrink-0" />
                  <span>{t.insights.anomalyTitle}</span>
                </div>
                <p className="text-amber-950 leading-relaxed">
                  {anomalies && anomalies.anomalies_detected_count > 0
                    ? (language === 'hi'
                        ? `${anomalies.anomalies_detected_count} अचानक मूल्य उतार-चढ़ाव हाल के दिनों में चिन्हित किए गए।`
                        : `Detected ${anomalies.anomalies_detected_count} statistical price variations diverging from recent trend.`)
                    : t.insights.noAnomalies}
                </p>
                <div className="text-[10px] text-amber-800/80 pt-0.5">
                  {language === 'hi'
                    ? 'पहचान पद्धति: असामान्य मूल्य गति सूचकांक विश्लेषण।'
                    : 'Analysis: Unusual Price Movement & Volatility Detection.'}
                </div>
              </div>

              {/* Transparency Disclaimer */}
              <div className="p-3 rounded-2xl bg-slate-50 border border-slate-200 text-slate-500 text-[11px] leading-relaxed">
                <strong>{t.common.sourceNotice}:</strong> {t.forecasts.disclaimer}
              </div>
            </div>
          </div>

          <Link
            to="/insights"
            className="w-full py-2.5 px-4 bg-slate-100 hover:bg-slate-200 text-slate-800 rounded-xl text-xs font-bold flex items-center justify-center gap-1.5 transition min-h-[44px]"
          >
            <span>{t.dashboard.anomaly.viewAll}</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>
      </div>
    </div>
  );
}
