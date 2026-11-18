import React, { useState, useEffect } from 'react';
import {
  LineChart,
  Cpu,
  Sparkles,
  Database,
  Layers,
  CheckCircle2,
  AlertTriangle,
  ArrowRight,
  TrendingUp,
  TrendingDown,
  BarChart2,
  RefreshCw,
  HelpCircle,
  Calendar,
  ShieldCheck,
  Info,
} from 'lucide-react';
import { api } from '../services/api';
import { useLanguage } from '../context/LanguageContext';
import PriceChart from '../components/PriceChart';
import StatCard from '../components/StatCard';
import EmptyState from '../components/EmptyState';

export default function PriceForecasts() {
  const { t, language, getCropName, formatCurrency, formatDate, formatNumber } = useLanguage();
  const [crops, setCrops] = useState([]);
  const [markets, setMarkets] = useState([]);
  const [metrics, setMetrics] = useState([]);
  const [selectedCropId, setSelectedCropId] = useState('');
  const [selectedMarketId, setSelectedMarketId] = useState('');
  const [forecastHorizon, setForecastHorizon] = useState('7');

  const [forecastBatch, setForecastBatch] = useState(null);
  const [historyData, setHistoryData] = useState([]);
  const [loading, setLoading] = useState(true);
  const [forecastLoading, setForecastLoading] = useState(false);
  const [trainLoading, setTrainLoading] = useState(false);
  const [error, setError] = useState(null);

  // Load crops, markets, and trained model metrics
  useEffect(() => {
    async function loadData() {
      setLoading(true);
      try {
        const [cropsRes, marketsRes, metricsRes] = await Promise.all([
          api.getCrops(),
          api.getMarkets(),
          api.getModelMetrics(),
        ]);
        setCrops(cropsRes);
        setMarkets(marketsRes);
        setMetrics(metricsRes);

        if (cropsRes.length > 0 && !selectedCropId) setSelectedCropId(String(cropsRes[0].id));
        if (marketsRes.length > 0 && !selectedMarketId) setSelectedMarketId(String(marketsRes[0].id));
      } catch (err) {
        console.error('Failed to load forecast page data:', err);
        setError(t.common.error);
      } finally {
        setLoading(false);
      }
    }
    loadData();
  }, [t.common.error]);

  // Fetch forecast and historical prices when pair changes
  const fetchForecastAndHistory = async () => {
    if (!selectedCropId || !selectedMarketId) return;
    setForecastLoading(true);
    setError(null);
    try {
      const [forecastRes, trendsRes] = await Promise.allSettled([
        api.getForecast(
          Number(selectedCropId),
          Number(selectedMarketId),
          Number(forecastHorizon)
        ),
        api.getPriceTrends({
          crop_id: Number(selectedCropId),
          market_id: Number(selectedMarketId),
        }),
      ]);

      if (forecastRes.status === 'fulfilled') {
        setForecastBatch(forecastRes.value);
      } else {
        setForecastBatch(null);
        setError(forecastRes.reason?.message || 'Forecast not available for this series.');
      }

      if (trendsRes.status === 'fulfilled') {
        const sorted = (trendsRes.value?.trends || trendsRes.value || []).slice(-45);
        setHistoryData(sorted);
      } else {
        setHistoryData([]);
      }
    } catch (err) {
      console.error(err);
      setForecastBatch(null);
      setError(err.message || 'Forecast retrieval encountered an error.');
    } finally {
      setForecastLoading(false);
    }
  };

  useEffect(() => {
    fetchForecastAndHistory();
  }, [selectedCropId, selectedMarketId, forecastHorizon]);

  // Train model on demand
  const handleTrainModel = async () => {
    if (!selectedCropId || !selectedMarketId) return;
    setTrainLoading(true);
    setError(null);
    try {
      await api.triggerModelTrain({
        crop_id: Number(selectedCropId),
        market_id: Number(selectedMarketId),
        horizon_days: Number(forecastHorizon),
      });
      const updatedMetrics = await api.getModelMetrics();
      setMetrics(updatedMetrics);
      await fetchForecastAndHistory();
    } catch (err) {
      setError(err.message || 'Training failed.');
    } finally {
      setTrainLoading(false);
    }
  };

  const selectedCrop = crops.find((c) => String(c.id) === String(selectedCropId));
  const selectedMarket = markets.find((m) => String(m.id) === String(selectedMarketId));

  const currentMetric = metrics.find(
    (m) =>
      (m.crop_id === Number(selectedCropId) || (selectedCrop && m.crop_name.toLowerCase() === selectedCrop.name.toLowerCase())) &&
      (m.market_id === Number(selectedMarketId) || (selectedMarket && m.market_name.toLowerCase().includes(selectedMarket.name.toLowerCase())))
  );

  const lastActualPrice = historyData.length > 0 ? historyData[historyData.length - 1].modal_price : null;

  return (
    <div className="space-y-8">
      {/* Page Title & Context Header */}
      <div>
        <div className="inline-flex items-center gap-1.5 px-3 py-1 bg-purple-50 border border-purple-200 text-purple-700 text-xs font-bold rounded-full mb-2">
          <Cpu className="w-3.5 h-3.5" />
          {t.forecasts.badge}
        </div>
        <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 tracking-tight">
          {t.forecasts.title}
        </h1>
        <p className="text-sm sm:text-base text-slate-600 mt-1 max-w-3xl leading-relaxed">
          {t.forecasts.subtitle}
        </p>
      </div>

      {/* Control Panel: Select Commodity, Mandi, and Horizon */}
      <div className="bg-white border border-slate-200 rounded-3xl p-5 sm:p-6 shadow-2xs space-y-4">
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div>
            <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider mb-2">
              {t.common.commodity}:
            </label>
            <select
              value={selectedCropId}
              onChange={(e) => setSelectedCropId(e.target.value)}
              className="w-full min-h-[46px] px-4 py-2.5 bg-slate-50 border border-slate-200 rounded-xl text-sm font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-emerald-600 focus:bg-white transition"
            >
              {crops.map((c) => (
                <option key={c.id} value={c.id}>
                  {getCropName(c.name)} {c.category ? `(${c.category})` : ''}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider mb-2">
              {t.common.market}:
            </label>
            <select
              value={selectedMarketId}
              onChange={(e) => setSelectedMarketId(e.target.value)}
              className="w-full min-h-[46px] px-4 py-2.5 bg-slate-50 border border-slate-200 rounded-xl text-sm font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-emerald-600 focus:bg-white transition"
            >
              {markets.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name} ({m.state})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-bold text-slate-700 uppercase tracking-wider mb-2">
              {t.forecasts.selectHorizon}:
            </label>
            <select
              value={forecastHorizon}
              onChange={(e) => setForecastHorizon(e.target.value)}
              className="w-full min-h-[46px] px-4 py-2.5 bg-slate-50 border border-slate-200 rounded-xl text-sm font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-emerald-600 focus:bg-white transition"
            >
              <option value="7">{t.forecasts.horizon7}</option>
              <option value="14">{t.forecasts.horizon14}</option>
              <option value="30">{t.forecasts.horizon30}</option>
            </select>
          </div>
        </div>

        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-3 border-t border-slate-100 text-xs">
          <div className="flex items-center gap-2 text-slate-600">
            <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span>
            <span>{t.forecasts.engineInfo}</span>
          </div>
          <button
            onClick={handleTrainModel}
            disabled={trainLoading}
            className="min-h-[44px] inline-flex items-center justify-center gap-2 px-4 py-2 bg-purple-50 text-purple-700 border border-purple-200 hover:bg-purple-100 rounded-xl font-bold transition active:scale-95 disabled:opacity-50"
          >
            <RefreshCw className={`w-4 h-4 ${trainLoading ? 'animate-spin' : ''}`} />
            {trainLoading ? t.forecasts.fittingBtn : t.forecasts.refitBtn}
          </button>
        </div>
      </div>

      {/* Main Interactive Forecast & Historical Chart */}
      <div className="space-y-2">
        <PriceChart
          data={historyData}
          forecastData={forecastBatch?.forecasts || []}
          cropName={selectedCrop?.name || ''}
          marketName={selectedMarket?.name || ''}
        />
      </div>

      {/* Plain Language Farmer Explanation & Decision Support Card */}
      <div className="bg-gradient-to-br from-emerald-50/70 to-teal-50/40 border border-emerald-200 rounded-3xl p-6 sm:p-7 shadow-2xs space-y-4">
        <div className="flex items-center gap-2.5">
          <div className="p-2 bg-emerald-600 text-white rounded-xl shadow-xs">
            <ShieldCheck className="w-5 h-5" />
          </div>
          <div>
            <h3 className="text-base sm:text-lg font-bold text-slate-900">
              {t.forecasts.farmerGuideTitle}
            </h3>
            <p className="text-xs text-slate-600">
              {t.forecasts.farmerGuideSubtitle}
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 pt-2">
          <div className="p-4 bg-white/90 border border-emerald-100 rounded-2xl shadow-2xs">
            <div className="text-xs font-bold text-emerald-800 uppercase tracking-wider mb-1">
              {t.forecasts.guideItems.item1Title}
            </div>
            <p className="text-xs text-slate-600 leading-relaxed">
              {t.forecasts.guideItems.item1Desc}
            </p>
          </div>

          <div className="p-4 bg-white/90 border border-emerald-100 rounded-2xl shadow-2xs">
            <div className="text-xs font-bold text-emerald-800 uppercase tracking-wider mb-1">
              {t.forecasts.guideItems.item2Title}
            </div>
            <p className="text-xs text-slate-600 leading-relaxed">
              {t.forecasts.guideItems.item2Desc}
            </p>
          </div>

          <div className="p-4 bg-white/90 border border-emerald-100 rounded-2xl shadow-2xs">
            <div className="text-xs font-bold text-emerald-800 uppercase tracking-wider mb-1">
              {t.forecasts.guideItems.item3Title}
            </div>
            <p className="text-xs text-slate-600 leading-relaxed">
              {t.forecasts.guideItems.item3Desc}
            </p>
          </div>
        </div>

        {/* Official Disclaimer */}
        <div className="p-3.5 bg-amber-50/90 border border-amber-200 rounded-xl text-xs text-amber-900 flex items-start gap-2.5">
          <AlertTriangle className="w-4 h-4 text-amber-700 shrink-0 mt-0.5" />
          <div>
            {t.forecasts.disclaimer}
          </div>
        </div>
      </div>

      {/* Model Benchmark & Validation Metrics Card */}
      {currentMetric ? (
        <div className="bg-white border border-slate-200 rounded-3xl p-6 sm:p-7 shadow-2xs space-y-5">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-100">
            <div>
              <h3 className="text-base sm:text-lg font-bold text-slate-900 flex items-center gap-2">
                <CheckCircle2 className="w-5 h-5 text-emerald-600" />
                {t.forecasts.holdoutTitle}: {getCropName(currentMetric.crop_name)} @ {currentMetric.market_name}
              </h3>
              <p className="text-xs text-slate-500 mt-0.5">
                {t('forecasts.holdoutSubtitle', {
                  train: formatNumber(currentMetric.train_samples),
                  test: formatNumber(currentMetric.test_samples),
                })}
              </p>
            </div>
            <span className="self-start sm:self-auto px-3 py-1 bg-emerald-50 text-emerald-800 text-xs font-bold rounded-xl border border-emerald-200">
              {t.forecasts.verifiedBadge}
            </span>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
            <div className="p-4 bg-slate-50 rounded-2xl border border-slate-200">
              <div className="text-xs font-semibold text-slate-500">{t.forecasts.metrics.mae}</div>
              <div className="text-xl sm:text-2xl font-extrabold text-slate-900 my-1">
                {formatCurrency(currentMetric.mae)}
              </div>
              <div className="text-[11px] text-slate-500">
                {t.forecasts.metrics.baselineMae} {formatCurrency(currentMetric.baseline_mae)}
              </div>
            </div>

            <div className="p-4 bg-slate-50 rounded-2xl border border-slate-200">
              <div className="text-xs font-semibold text-slate-500">{t.forecasts.metrics.rmse}</div>
              <div className="text-xl sm:text-2xl font-extrabold text-slate-900 my-1">
                {formatCurrency(currentMetric.rmse)}
              </div>
              <div className="text-[11px] text-slate-500">
                {t.forecasts.metrics.baselineRmse} {formatCurrency(currentMetric.baseline_rmse)}
              </div>
            </div>

            <div className="p-4 bg-slate-50 rounded-2xl border border-slate-200">
              <div className="text-xs font-semibold text-slate-500">{t.forecasts.metrics.mape}</div>
              <div className="text-xl sm:text-2xl font-extrabold text-purple-700 my-1">
                {currentMetric.mape.toFixed(2)}%
              </div>
              <div className="text-[11px] text-slate-500">
                {currentMetric.mape < 10 ? t.forecasts.metrics.highAccuracy : t.forecasts.metrics.moderateDispersion}
              </div>
            </div>

            <div className="p-4 bg-slate-50 rounded-2xl border border-slate-200">
              <div className="text-xs font-semibold text-slate-500">{t.forecasts.metrics.r2}</div>
              <div className="text-xl sm:text-2xl font-extrabold text-emerald-700 my-1">
                {currentMetric.r2_score.toFixed(3)}
              </div>
              <div className="text-[11px] text-slate-500">
                {currentMetric.r2_score > 0.7 ? t.forecasts.metrics.strongCorrelation : t.forecasts.metrics.usableTrend}
              </div>
            </div>
          </div>
        </div>
      ) : (
        <div className="p-5 bg-amber-50 border border-amber-200 rounded-2xl text-amber-900 text-xs sm:text-sm flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <span>{t.common.emptyDesc}</span>
        </div>
      )}

      {/* Generated Forecast Schedule Table */}
      {forecastBatch && forecastBatch.forecasts && forecastBatch.forecasts.length > 0 ? (
        <div className="bg-white border border-slate-200 rounded-3xl shadow-2xs overflow-hidden">
          <div className="px-6 py-4 bg-slate-50 border-b border-slate-200 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div>
              <h3 className="font-bold text-slate-900 text-base flex items-center gap-2">
                <Sparkles className="w-4 h-4 text-purple-600" />
                {t('forecasts.scheduleTitle', { horizon: forecastBatch.horizon_days })}
              </h3>
              <p className="text-xs text-slate-500">
                {t('forecasts.scheduleSubtitle', {
                  crop: getCropName(forecastBatch.crop_name),
                  market: forecastBatch.market_name,
                  date: formatDate(forecastBatch.generated_at),
                })}
              </p>
            </div>
            <span className="text-xs font-bold text-emerald-800 bg-emerald-50 px-3 py-1 rounded-full border border-emerald-200 self-start sm:self-auto">
              {t.common.unitQuintal}
            </span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm text-slate-700">
              <thead className="bg-slate-50/60 border-b border-slate-200 text-xs font-bold uppercase text-slate-500 tracking-wider">
                <tr>
                  <th className="px-6 py-3.5">{t.forecasts.scheduleTable.date}</th>
                  <th className="px-6 py-3.5">{t.forecasts.scheduleTable.crop}</th>
                  <th className="px-6 py-3.5">{t.forecasts.scheduleTable.mandi}</th>
                  <th className="px-6 py-3.5 text-right">{t.forecasts.scheduleTable.price}</th>
                  <th className="px-6 py-3.5 text-right">{t.forecasts.scheduleTable.trend}</th>
                  <th className="px-6 py-3.5 text-right">{t.forecasts.scheduleTable.confidence}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {forecastBatch.forecasts.map((f, i) => {
                  const diffFromLast = lastActualPrice ? f.predicted_modal_price - lastActualPrice : null;
                  const isUp = diffFromLast && diffFromLast > 0;
                  const isDown = diffFromLast && diffFromLast < 0;

                  return (
                    <tr key={i} className="hover:bg-slate-50/80 transition">
                      <td className="px-6 py-4 font-bold text-slate-900 flex items-center gap-2">
                        <Calendar className="w-4 h-4 text-slate-400" />
                        {formatDate(f.forecast_date)}
                      </td>
                      <td className="px-6 py-4 text-slate-700 font-medium">{getCropName(f.crop_name)}</td>
                      <td className="px-6 py-4 text-slate-700">{f.market_name}</td>
                      <td className="px-6 py-4 text-right font-extrabold text-purple-700 text-base">
                        {formatCurrency(f.predicted_modal_price)}
                        <span className="text-xs font-normal text-slate-400 ml-1">{t.common.perQuintal}</span>
                      </td>
                      <td className="px-6 py-4 text-right">
                        {diffFromLast !== null ? (
                          <span
                            className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-bold ${
                              isUp
                                ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                                : isDown
                                ? 'bg-rose-50 text-rose-700 border border-rose-200'
                                : 'bg-slate-50 text-slate-600 border border-slate-200'
                            }`}
                          >
                            {isUp && <TrendingUp className="w-3.5 h-3.5" />}
                            {isDown && <TrendingDown className="w-3.5 h-3.5" />}
                            {isUp
                              ? t('forecasts.trendUp', { diff: Math.round(diffFromLast) })
                              : isDown
                              ? t('forecasts.trendDown', { diff: Math.round(Math.abs(diffFromLast)) })
                              : t.forecasts.trendFlat}
                          </span>
                        ) : (
                          <span className="text-slate-400 text-xs">—</span>
                        )}
                      </td>
                      <td className="px-6 py-4 text-right text-xs font-mono text-slate-600 font-semibold">
                        {formatCurrency(f.confidence_lower)} – {formatCurrency(f.confidence_upper)}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      ) : forecastLoading ? (
        <div className="bg-white border border-slate-200 rounded-3xl p-12 text-center shadow-2xs">
          <RefreshCw className="w-8 h-8 text-purple-600 animate-spin mx-auto mb-3" />
          <p className="text-sm font-bold text-slate-700">{t.forecasts.loadingForecast}</p>
        </div>
      ) : null}

      {/* Available Trained Models Table */}
      <div className="bg-white border border-slate-200 rounded-3xl p-6 sm:p-7 shadow-2xs space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div>
            <h3 className="text-base sm:text-lg font-bold text-slate-900 flex items-center gap-2">
              <Database className="w-5 h-5 text-emerald-600" />
              {t('forecasts.registryTitle', { count: metrics.length })}
            </h3>
            <p className="text-xs text-slate-500">
              {t.forecasts.registrySubtitle}
            </p>
          </div>
          <span className="text-xs font-bold text-slate-600 bg-slate-100 px-3 py-1 rounded-lg border border-slate-200 self-start sm:self-auto">
            {t.forecasts.algorithmBadge}
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs text-slate-700">
            <thead className="bg-slate-50 border-b border-slate-200 text-slate-500 uppercase font-bold tracking-wider">
              <tr>
                <th className="px-4 py-3">{t.forecasts.registryTable.crop}</th>
                <th className="px-4 py-3">{t.forecasts.registryTable.mandi}</th>
                <th className="px-4 py-3 text-right">{t.forecasts.registryTable.mae}</th>
                <th className="px-4 py-3 text-right">{t.forecasts.registryTable.baselineMae}</th>
                <th className="px-4 py-3 text-right">{t.forecasts.registryTable.rmse}</th>
                <th className="px-4 py-3 text-right">{t.forecasts.registryTable.mape}</th>
                <th className="px-4 py-3 text-right">{t.forecasts.registryTable.r2}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 font-medium">
              {metrics.map((m) => (
                <tr key={m.id} className="hover:bg-slate-50/80 transition">
                  <td className="px-4 py-3 font-bold text-slate-900">{getCropName(m.crop_name)}</td>
                  <td className="px-4 py-3 text-slate-600">{m.market_name}</td>
                  <td className="px-4 py-3 text-right font-bold text-emerald-800">
                    {formatCurrency(m.mae)}
                  </td>
                  <td className="px-4 py-3 text-right text-slate-400">
                    {formatCurrency(m.baseline_mae)}
                  </td>
                  <td className="px-4 py-3 text-right text-slate-600">
                    {formatCurrency(m.rmse)}
                  </td>
                  <td className="px-4 py-3 text-right font-mono font-bold text-purple-700">
                    {m.mape.toFixed(2)}%
                  </td>
                  <td className="px-4 py-3 text-right font-mono font-bold text-slate-800">
                    {m.r2_score.toFixed(3)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
