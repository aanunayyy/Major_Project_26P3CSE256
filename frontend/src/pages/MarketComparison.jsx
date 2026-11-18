import React, { useState, useEffect } from 'react';
import { useLocation as useRouterLocation } from 'react-router-dom';
import {
  Scale,
  Truck,
  DollarSign,
  MapPin,
  ArrowRight,
  ShieldCheck,
  RefreshCw,
  Sprout,
  AlertTriangle,
  TrendingUp,
  TrendingDown,
  Info,
  ChevronDown,
  ChevronUp,
  Sliders,
  CheckCircle2,
  Calendar,
  RotateCcw,
  Award,
  Navigation,
  Compass,
} from 'lucide-react';
import { api } from '../services/api';
import { useLanguage } from '../context/LanguageContext';
import { useLocation as useUserLocation } from '../context/LocationContext';
import EmptyState from '../components/EmptyState';

export default function MarketComparison() {
  const { t, language, getCropName, formatCurrency, formatDate, formatNumber } = useLanguage();
  const routerLocation = useRouterLocation();
  const { location: userLocation, loading: locationLoading, refreshLocation } = useUserLocation();

  // Read URL search params if user navigated intentionally with carry-over
  const queryParams = new URLSearchParams(routerLocation.search);
  const initialCrop = queryParams.get('crop_id') || '';
  const initialOrigin = queryParams.get('origin_market_id') || '';

  const [crops, setCrops] = useState([]);
  const [markets, setMarkets] = useState([]);

  // Form selections - start explicitly empty unless explicitly passed via URL
  const [selectedCropId, setSelectedCropId] = useState(initialCrop);
  const [originMarketId, setOriginMarketId] = useState(initialOrigin);
  const [quantityQuintals, setQuantityQuintals] = useState(15.0);
  const [costPerKm, setCostPerKm] = useState(3.5);
  const [manualDistance, setManualDistance] = useState('');
  const [useManualDistance, setUseManualDistance] = useState(false);
  const [useForecast, setUseForecast] = useState(true);

  // Validation errors
  const [validationErrors, setValidationErrors] = useState({});

  const [comparisonData, setComparisonData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [expandedMarketId, setExpandedMarketId] = useState(null);

  // Anomaly modal state
  const [anomalyLoading, setAnomalyLoading] = useState(false);
  const [anomalyData, setAnomalyData] = useState(null);
  const [selectedAnomalyMarket, setSelectedAnomalyMarket] = useState(null);

  // Risk state
  const [riskData, setRiskData] = useState({});

  // Helper: Match nearest mandi to user's detected location
  const findNearestMandi = (mList, loc) => {
    if (!mList?.length || !loc) return null;
    const lat = loc.latitude;
    const lon = loc.longitude;
    const city = (loc.city || '').toLowerCase().trim();
    const region = (loc.region || '').toLowerCase().trim();

    if (lat != null && lon != null) {
      let closest = null;
      let minD = Infinity;
      for (const m of mList) {
        if (m.latitude != null && m.longitude != null) {
          const d = Math.hypot(m.latitude - lat, m.longitude - lon);
          if (d < minD) {
            minD = d;
            closest = m;
          }
        }
      }
      if (closest) return closest;
    }

    if (city) {
      const match = mList.find(
        (m) =>
          m.name.toLowerCase().includes(city) ||
          m.district.toLowerCase().includes(city) ||
          m.state.toLowerCase().includes(city)
      );
      if (match) return match;
    }

    if (region) {
      const match = mList.find(
        (m) =>
          m.state.toLowerCase().includes(region) ||
          region.includes(m.state.toLowerCase()) ||
          m.district.toLowerCase().includes(region)
      );
      if (match) return match;
    }

    return mList[0];
  };

  useEffect(() => {
    async function loadInitialData() {
      setLoading(true);
      try {
        const [cList, mList] = await Promise.all([api.getCrops(), api.getMarkets()]);
        setCrops(cList || []);
        setMarkets(mList || []);

        let targetCrop = initialCrop;
        let targetOrigin = initialOrigin;

        // If no explicit origin provided in URL, automatically resolve nearest mandi using detected location
        if (!targetOrigin && mList && mList.length > 0) {
          const nearest = findNearestMandi(mList, userLocation);
          if (nearest) {
            targetOrigin = String(nearest.id);
            setOriginMarketId(targetOrigin);
          }
        }

        // If no explicit crop provided in URL, pick the first commodity (e.g. Wheat) for intelligent pre-recommendation
        if (!targetCrop && cList && cList.length > 0) {
          targetCrop = String(cList[0].id);
          setSelectedCropId(targetCrop);
        }

        if (targetCrop && targetOrigin) {
          executeComparison(targetCrop, targetOrigin);
        }
      } catch (err) {
        console.error('Failed to initialize comparison page:', err);
      } finally {
        setLoading(false);
      }
    }
    loadInitialData();
  }, [userLocation]);

  const executeComparison = async (cropIdToUse, originIdToUse) => {
    const cId = cropIdToUse !== undefined ? cropIdToUse : selectedCropId;
    const oId = originIdToUse !== undefined ? originIdToUse : originMarketId;

    const errors = {};
    if (!cId) {
      errors.crop = t.comparison.validationCrop || 'Please select a crop to compare mandis.';
    }
    if (!oId) {
      errors.origin = t.comparison.validationOrigin || 'Please select an origin mandi.';
    }

    if (Object.keys(errors).length > 0) {
      setValidationErrors(errors);
      return;
    }

    setValidationErrors({});
    setRefreshing(true);
    try {
      const params = {
        crop_id: cId,
        quantity_quintals: quantityQuintals || 10.0,
        origin_market_id: oId,
        cost_per_km: costPerKm || 3.5,
        use_forecast: useForecast,
        manual_distance_km: useManualDistance && manualDistance ? parseFloat(manualDistance) : undefined,
      };
      const res = await api.compareMarkets(params);
      setComparisonData(res);
    } catch (err) {
      console.error('Failed to load comparison data:', err);
    } finally {
      setRefreshing(false);
    }
  };

  const handleManualCompare = () => {
    executeComparison(selectedCropId, originMarketId);
  };

  const handleReset = () => {
    setSelectedCropId('');
    setOriginMarketId('');
    setQuantityQuintals(15.0);
    setCostPerKm(3.5);
    setManualDistance('');
    setUseManualDistance(false);
    setUseForecast(true);
    setComparisonData(null);
    setValidationErrors({});
    setExpandedMarketId(null);
  };

  // Recalculate if user already ran a comparison and alters parameters
  useEffect(() => {
    if (comparisonData && selectedCropId && originMarketId) {
      executeComparison(selectedCropId, originMarketId);
    }
  }, [quantityQuintals, costPerKm, useForecast, useManualDistance, manualDistance]);

  const loadAnomalies = async (market) => {
    setSelectedAnomalyMarket(market);
    setAnomalyLoading(true);
    try {
      const res = await api.getPriceAnomalies(selectedCropId, market.market_id);
      setAnomalyData(res);
    } catch (err) {
      console.error('Failed to load anomalies:', err);
      setAnomalyData(null);
    } finally {
      setAnomalyLoading(false);
    }
  };

  const loadRisk = async (marketId) => {
    if (riskData[marketId]) return;
    try {
      const r = await api.getMarketRisk(selectedCropId, marketId);
      setRiskData((prev) => ({ ...prev, [marketId]: r }));
    } catch (err) {
      console.error('Failed to load risk data:', err);
    }
  };

  const toggleRowExpansion = (marketId) => {
    if (expandedMarketId === marketId) {
      setExpandedMarketId(null);
    } else {
      setExpandedMarketId(marketId);
      loadRisk(marketId);
    }
  };

  const selectedCrop = crops.find((c) => String(c.id) === String(selectedCropId));
  const recommendations = comparisonData?.recommendations || [];

  return (
    <div className="space-y-8 max-w-7xl mx-auto pb-10">
      {/* Header */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-1.5 px-3 py-1 bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-bold rounded-full mb-2">
            <Scale className="w-3.5 h-3.5 text-emerald-700" />
            <span>{t.comparison.badge}</span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-black text-slate-900 tracking-tight">
            {t.comparison.title}
          </h1>
          <p className="text-sm text-slate-500 mt-1 max-w-2xl">
            {t.comparison.subtitle}
          </p>
        </div>

        {comparisonData && (
          <button
            onClick={handleManualCompare}
            disabled={refreshing}
            className="inline-flex items-center gap-2 px-5 py-2.5 bg-emerald-800 hover:bg-emerald-900 text-white rounded-xl text-sm font-bold shadow-xs transition disabled:opacity-50 min-h-[44px] self-start lg:self-auto"
          >
            <RefreshCw className={`w-4 h-4 ${refreshing ? 'animate-spin' : ''}`} />
            <span>{refreshing ? t.common.loading : t.common.refresh}</span>
          </button>
        )}
      </div>

      {/* Decision Support Parameters Bar */}
      <div className="bg-white border border-slate-200/90 rounded-3xl p-6 shadow-xs space-y-4">
        {/* Origin Location / GPS Bar */}
        <div className="bg-emerald-50/80 border border-emerald-200 rounded-2xl p-4 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 text-xs text-slate-700">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-xl bg-emerald-800 text-white flex items-center justify-center shrink-0 shadow-2xs">
              <Navigation className="w-4 h-4 text-emerald-300" />
            </div>
            <div>
              <div className="font-extrabold text-slate-900 text-sm flex items-center gap-2">
                <span>
                  {language === 'hi' ? 'आपकी प्रस्थान स्थिति:' : 'Dispatch Location:'}
                </span>
                <span className="text-emerald-800 font-bold">
                  {userLocation?.city || userLocation?.region || 'Delhi'}
                  {userLocation?.country ? `, ${userLocation.country}` : ''}
                </span>
              </div>
              <p className="text-slate-500 text-[11px] mt-0.5">
                {t.comparison.locationFallbackNotice}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 w-full sm:w-auto">
            <button
              type="button"
              onClick={refreshLocation}
              disabled={locationLoading}
              className="px-3 py-1.5 rounded-xl bg-white border border-slate-300 hover:bg-slate-100 text-slate-700 font-bold transition flex items-center gap-1.5 shadow-2xs"
            >
              <Compass className={`w-3.5 h-3.5 text-emerald-700 ${locationLoading ? 'animate-spin' : ''}`} />
              <span>{t.comparison.useCurrentLocation}</span>
            </button>
          </div>
        </div>

        <div className="flex items-center justify-between pb-3 border-b border-slate-100 text-slate-800 font-bold text-sm">
          <div className="flex items-center gap-2">
            <Sliders className="w-4 h-4 text-emerald-700" />
            <span>{t.comparison.configHeading}</span>
          </div>
          {(selectedCropId || originMarketId || comparisonData) && (
            <button
              onClick={handleReset}
              className="text-xs font-bold text-slate-500 hover:text-slate-800 inline-flex items-center gap-1.5 transition"
            >
              <RotateCcw className="w-3.5 h-3.5" />
              <span>{t.comparison.resetBtn}</span>
            </button>
          )}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {/* Crop Selector */}
          <div>
            <label className="block text-xs font-bold text-slate-700 uppercase mb-1.5">
              {t.common.commodity}: <span className="text-rose-500">*</span>
            </label>
            <select
              value={selectedCropId}
              onChange={(e) => {
                setSelectedCropId(e.target.value);
                if (validationErrors.crop) {
                  setValidationErrors((prev) => ({ ...prev, crop: null }));
                }
              }}
              className={`w-full px-3.5 py-2.5 bg-slate-50 border rounded-xl text-sm font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-emerald-700 min-h-[44px] ${
                validationErrors.crop ? 'border-rose-400 bg-rose-50/40 ring-1 ring-rose-400' : 'border-slate-300'
              }`}
            >
              <option value="" disabled>
                {t.comparison.selectCropPlaceholder}
              </option>
              {crops.map((c) => (
                <option key={c.id} value={c.id}>
                  {getCropName(c.name)}
                </option>
              ))}
            </select>
            {validationErrors.crop && (
              <p className="text-xs text-rose-600 font-bold mt-1.5 flex items-center gap-1">
                <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
                <span>{validationErrors.crop}</span>
              </p>
            )}
          </div>

          {/* Origin Mandi */}
          <div>
            <label className="block text-xs font-bold text-slate-700 uppercase mb-1.5">
              {t.comparison.originLabel}: <span className="text-rose-500">*</span>
            </label>
            <select
              value={originMarketId}
              onChange={(e) => {
                setOriginMarketId(e.target.value);
                if (validationErrors.origin) {
                  setValidationErrors((prev) => ({ ...prev, origin: null }));
                }
              }}
              className={`w-full px-3.5 py-2.5 bg-slate-50 border rounded-xl text-sm font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-emerald-700 min-h-[44px] ${
                validationErrors.origin ? 'border-rose-400 bg-rose-50/40 ring-1 ring-rose-400' : 'border-slate-300'
              }`}
            >
              <option value="" disabled>
                {t.comparison.selectOriginPlaceholder}
              </option>
              {markets.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name} ({m.district}, {m.state})
                </option>
              ))}
            </select>
            {validationErrors.origin && (
              <p className="text-xs text-rose-600 font-bold mt-1.5 flex items-center gap-1">
                <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
                <span>{validationErrors.origin}</span>
              </p>
            )}
          </div>

          {/* Quantity in Quintals */}
          <div>
            <label className="block text-xs font-bold text-slate-700 uppercase mb-1.5">
              {t.comparison.quantityLabel}:
            </label>
            <div className="relative">
              <input
                type="number"
                min="1"
                max="500"
                step="1"
                value={quantityQuintals}
                onChange={(e) => setQuantityQuintals(Math.max(1, parseFloat(e.target.value) || 1))}
                className="w-full px-3.5 py-2.5 bg-slate-50 border border-slate-300 rounded-xl text-sm font-bold text-slate-800 focus:outline-none focus:ring-2 focus:ring-emerald-700 min-h-[44px]"
              />
              <span className="absolute right-3.5 top-2.5 text-xs font-semibold text-slate-400">
                {t.common.quintal} (~{formatNumber(quantityQuintals * 100)} kg)
              </span>
            </div>
          </div>

          {/* Transport Rate */}
          <div>
            <label className="block text-xs font-bold text-slate-700 uppercase mb-1.5">
              {t.comparison.costPerKmLabel}:
            </label>
            <div className="relative">
              <input
                type="number"
                min="0.5"
                max="25"
                step="0.5"
                value={costPerKm}
                onChange={(e) => setCostPerKm(Math.max(0.5, parseFloat(e.target.value) || 3.5))}
                className="w-full px-3.5 py-2.5 bg-slate-50 border border-slate-300 rounded-xl text-sm font-bold text-slate-800 focus:outline-none focus:ring-2 focus:ring-emerald-700 min-h-[44px]"
              />
              <span className="absolute right-3.5 top-2.5 text-xs font-semibold text-slate-400">
                ₹ / {t.common.km}
              </span>
            </div>
          </div>
        </div>

        {/* Advanced Controls & Compare Action Button */}
        <div className="mt-4 pt-4 border-t border-slate-100 flex flex-wrap items-center justify-between gap-4 text-xs">
          <div className="flex items-center gap-6">
            <label className="inline-flex items-center gap-2 cursor-pointer text-slate-700 font-medium min-h-[44px]">
              <input
                type="checkbox"
                checked={useForecast}
                onChange={(e) => setUseForecast(e.target.checked)}
                className="w-4 h-4 text-emerald-700 rounded focus:ring-emerald-600 border-slate-300"
              />
              <span>{t.comparison.useForecastLabel}</span>
            </label>

            <label className="inline-flex items-center gap-2 cursor-pointer text-slate-700 font-medium min-h-[44px]">
              <input
                type="checkbox"
                checked={useManualDistance}
                onChange={(e) => setUseManualDistance(e.target.checked)}
                className="w-4 h-4 text-emerald-700 rounded focus:ring-emerald-600 border-slate-300"
              />
              <span>{t.comparison.manualDistanceLabel}</span>
            </label>
          </div>

          {useManualDistance && (
            <div className="flex items-center gap-2">
              <span className="text-slate-500 font-medium">{t.comparison.manualDistanceLabel}:</span>
              <input
                type="number"
                min="0"
                placeholder="45"
                value={manualDistance}
                onChange={(e) => setManualDistance(e.target.value)}
                className="w-24 px-2.5 py-1.5 bg-white border border-slate-300 rounded-lg text-xs font-bold text-slate-800 focus:outline-none focus:ring-1 focus:ring-emerald-700 min-h-[40px]"
              />
              <span className="text-slate-500 font-semibold">{t.common.km}</span>
            </div>
          )}

          {/* Primary Action Button */}
          <button
            onClick={handleManualCompare}
            disabled={refreshing}
            className="px-6 py-2.5 bg-emerald-800 hover:bg-emerald-900 text-white rounded-xl text-sm font-bold shadow-xs transition disabled:opacity-50 min-h-[44px] ml-auto flex items-center gap-2"
          >
            <Scale className={`w-4 h-4 ${refreshing ? 'animate-spin' : ''}`} />
            <span>{t.comparison.compareActionBtn}</span>
          </button>
        </div>
      </div>

      {/* When no comparison has been executed yet */}
      {!comparisonData ? (
        <EmptyState
          title={t.comparison.initialPromptTitle}
          description={t.comparison.initialPromptDesc}
          icon={Scale}
          actionText={t.comparison.compareActionBtn}
          onAction={handleManualCompare}
        />
      ) : recommendations.length === 0 ? (
        <EmptyState
          title={t.cropPrices.noResultsTitle}
          description={t.cropPrices.noResultsDesc}
          icon={Scale}
        />
      ) : (
        <>
          {/* Executive Summary Banner */}
          <div className="bg-gradient-to-br from-emerald-900 via-teal-950 to-slate-900 text-white rounded-3xl p-6 sm:p-8 shadow-md">
            <div className="flex flex-col lg:flex-row items-start lg:items-center justify-between gap-6">
              <div className="space-y-2 max-w-3xl">
                <div className="inline-flex items-center gap-2 px-3 py-1 bg-emerald-500/20 border border-emerald-400/30 text-emerald-300 rounded-full text-xs font-semibold">
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                  <span>
                    {quantityQuintals} {t.common.quintal} {selectedCrop ? getCropName(selectedCrop.name) : ''}
                  </span>
                </div>
                <h2 className="text-2xl sm:text-3xl font-extrabold tracking-tight">
                  {t.dashboard.recommendation.recommendedMandi}: <span className="text-emerald-300">{comparisonData.best_market_by_net_return}</span>
                </h2>
                <p className="text-sm text-emerald-100/90 leading-relaxed">
                  {language === 'hi'
                    ? `${comparisonData.best_market_by_net_return} में फसल बेचने पर उच्चतम शुद्ध कमाई प्राप्त होगी। दूरी एवं भाड़ा खर्च घटाने के बाद भी यह अन्य मंडियों की तुलना में सबसे लाभदायक विकल्प है।`
                    : comparisonData.executive_summary}
                </p>
                <div className="text-[11px] text-emerald-200/60 pt-1">
                  {t.comparison.notice}
                </div>
              </div>

              <div className="bg-white/10 backdrop-blur-md border border-white/20 p-5 rounded-2xl shrink-0 w-full lg:w-72 space-y-2.5 text-xs">
                <div className="font-bold text-emerald-200 uppercase tracking-wider text-[11px]">
                  {t.comparison.configHeading}
                </div>
                <div className="flex justify-between text-slate-200">
                  <span>{t.comparison.originLabel}:</span>
                  <span className="font-semibold text-white">{comparisonData.origin_mandi || 'Farmer Node'}</span>
                </div>
                <div className="flex justify-between text-slate-200">
                  <span>{t.dashboard.stats.trackedMandis}:</span>
                  <span className="font-semibold text-white">{comparisonData.compared_markets_count} Mandis</span>
                </div>
                <div className="flex justify-between text-slate-200">
                  <span>{t.comparison.costPerKmLabel}:</span>
                  <span className="font-semibold text-white">₹{comparisonData.cost_per_km}/{t.common.km}</span>
                </div>
                <div className="pt-2 border-t border-white/10 flex justify-between font-bold text-emerald-300">
                  <span>{t.comparison.table.price}:</span>
                  <span>{comparisonData.best_market_by_price}</span>
                </div>
              </div>
            </div>
          </div>

          {/* Recommended Mandis Near You - Top 3 Cards Grid */}
          {recommendations.length > 0 && (() => {
            const topNetReturnItem = recommendations.find((r) => r.is_best_net_return) || recommendations[0];
            const highestPriceItem =
              recommendations.find((r) => r.is_highest_price) ||
              [...recommendations].sort((a, b) => b.latest_actual_price - a.latest_actual_price)[0];
            const lowestTransportItem =
              recommendations.find((r) => r.is_lowest_transport) ||
              [...recommendations].sort((a, b) => a.estimated_transport_cost - b.estimated_transport_cost)[0];

            return (
              <div className="space-y-4">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                  <div>
                    <h3 className="text-xl font-black text-slate-900 tracking-tight flex items-center gap-2">
                      <Award className="w-5 h-5 text-emerald-700" />
                      <span>{t.comparison.nearYouTitle}</span>
                    </h3>
                    <p className="text-xs text-slate-500 mt-0.5">
                      {t.comparison.nearYouSubtitle}
                    </p>
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                  {/* Card 1: Best Net Return */}
                  {topNetReturnItem && (
                    <div className="bg-gradient-to-br from-emerald-50 via-teal-50/30 to-white border-2 border-emerald-400/80 rounded-3xl p-5 shadow-xs flex flex-col justify-between space-y-4 relative overflow-hidden">
                      <div className="space-y-2">
                        <div className="flex items-center justify-between">
                          <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-black bg-emerald-600 text-white shadow-2xs">
                            🏆 {t.comparison.bestNetReturnBadge}
                          </span>
                          <span className="text-xs font-bold text-emerald-800 bg-emerald-100/80 px-2 py-0.5 rounded-lg border border-emerald-200">
                            #{topNetReturnItem.rank}
                          </span>
                        </div>
                        <div>
                          <h4 className="text-lg font-black text-slate-900">{topNetReturnItem.market_name}</h4>
                          <p className="text-xs text-slate-500 font-medium">
                            {topNetReturnItem.district}, {topNetReturnItem.state} • {topNetReturnItem.distance_km} {t.common.km}
                          </p>
                        </div>
                      </div>

                      <div className="p-3.5 bg-white/90 rounded-2xl border border-emerald-200/80 space-y-2">
                        <div className="flex items-baseline justify-between">
                          <span className="text-xs text-slate-500 font-semibold">{t.comparison.table.netReturn}:</span>
                          <span className="text-xl font-black text-emerald-800">
                            {formatCurrency(topNetReturnItem.estimated_net_return)}
                          </span>
                        </div>
                        <div className="pt-2 border-t border-slate-100 grid grid-cols-2 gap-2 text-[11px] text-slate-600">
                          <div>
                            <span className="block text-slate-400 font-medium">{t.comparison.table.price}</span>
                            <span className="font-bold text-slate-900">{formatCurrency(topNetReturnItem.latest_actual_price)}/Qtl</span>
                          </div>
                          <div>
                            <span className="block text-slate-400 font-medium">{t.comparison.table.transportCost}</span>
                            <span className="font-bold text-rose-700">-{formatCurrency(topNetReturnItem.estimated_transport_cost)}</span>
                          </div>
                        </div>
                      </div>
                    </div>
                  )}

                  {/* Card 2: Highest Quoted Price */}
                  {highestPriceItem && (
                    <div className="bg-gradient-to-br from-blue-50 via-indigo-50/30 to-white border-2 border-blue-300 rounded-3xl p-5 shadow-xs flex flex-col justify-between space-y-4">
                      <div className="space-y-2">
                        <div className="flex items-center justify-between">
                          <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-black bg-blue-700 text-white shadow-2xs">
                            💰 {t.comparison.highestPriceBadge}
                          </span>
                          <span className="text-xs font-bold text-blue-800 bg-blue-100/80 px-2 py-0.5 rounded-lg border border-blue-200">
                            #{highestPriceItem.rank}
                          </span>
                        </div>
                        <div>
                          <h4 className="text-lg font-black text-slate-900">{highestPriceItem.market_name}</h4>
                          <p className="text-xs text-slate-500 font-medium">
                            {highestPriceItem.district}, {highestPriceItem.state} • {highestPriceItem.distance_km} {t.common.km}
                          </p>
                        </div>
                      </div>

                      <div className="p-3.5 bg-white/90 rounded-2xl border border-blue-200/80 space-y-2">
                        <div className="flex items-baseline justify-between">
                          <span className="text-xs text-slate-500 font-semibold">{t.comparison.table.price}:</span>
                          <span className="text-xl font-black text-blue-900">
                            {formatCurrency(highestPriceItem.latest_actual_price)}/Qtl
                          </span>
                        </div>
                        <div className="pt-2 border-t border-slate-100 grid grid-cols-2 gap-2 text-[11px] text-slate-600">
                          <div>
                            <span className="block text-slate-400 font-medium">{t.comparison.table.netReturn}</span>
                            <span className="font-bold text-emerald-800">{formatCurrency(highestPriceItem.estimated_net_return)}</span>
                          </div>
                          <div>
                            <span className="block text-slate-400 font-medium">{t.comparison.table.transportCost}</span>
                            <span className="font-bold text-rose-700">-{formatCurrency(highestPriceItem.estimated_transport_cost)}</span>
                          </div>
                        </div>
                      </div>
                    </div>
                  )}

                  {/* Card 3: Lowest Transport Cost */}
                  {lowestTransportItem && (
                    <div className="bg-gradient-to-br from-amber-50 via-orange-50/30 to-white border-2 border-amber-300 rounded-3xl p-5 shadow-xs flex flex-col justify-between space-y-4">
                      <div className="space-y-2">
                        <div className="flex items-center justify-between">
                          <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-black bg-amber-700 text-white shadow-2xs">
                            🚚 {t.comparison.lowestTransportBadge}
                          </span>
                          <span className="text-xs font-bold text-amber-800 bg-amber-100/80 px-2 py-0.5 rounded-lg border border-amber-200">
                            #{lowestTransportItem.rank}
                          </span>
                        </div>
                        <div>
                          <h4 className="text-lg font-black text-slate-900">{lowestTransportItem.market_name}</h4>
                          <p className="text-xs text-slate-500 font-medium">
                            {lowestTransportItem.district}, {lowestTransportItem.state} • {lowestTransportItem.distance_km} {t.common.km}
                          </p>
                        </div>
                      </div>

                      <div className="p-3.5 bg-white/90 rounded-2xl border border-amber-200/80 space-y-2">
                        <div className="flex items-baseline justify-between">
                          <span className="text-xs text-slate-500 font-semibold">{t.comparison.table.transportCost}:</span>
                          <span className="text-xl font-black text-amber-900">
                            {formatCurrency(lowestTransportItem.estimated_transport_cost)}
                          </span>
                        </div>
                        <div className="pt-2 border-t border-slate-100 grid grid-cols-2 gap-2 text-[11px] text-slate-600">
                          <div>
                            <span className="block text-slate-400 font-medium">{t.comparison.table.price}</span>
                            <span className="font-bold text-slate-900">{formatCurrency(lowestTransportItem.latest_actual_price)}/Qtl</span>
                          </div>
                          <div>
                            <span className="block text-slate-400 font-medium">{t.comparison.table.netReturn}</span>
                            <span className="font-bold text-emerald-800">{formatCurrency(lowestTransportItem.estimated_net_return)}</span>
                          </div>
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              </div>
            );
          })()}

          {/* Ranked Market Opportunity Table */}
          <div className="bg-white border border-slate-200/90 rounded-3xl shadow-xs overflow-hidden">
            <div className="px-6 py-5 bg-slate-50/80 border-b border-slate-200 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <div>
                <h3 className="font-bold text-slate-900 text-base">
                  {t('comparison.resultsHeading', { count: recommendations.length })}
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  {t.comparison.subtitle}
                </p>
              </div>
              <div className="text-xs font-semibold text-slate-500 bg-white px-3 py-1.5 rounded-xl border border-slate-200">
                {t.comparison.quantityLabel}: <strong className="text-slate-800">{quantityQuintals} {t.common.quintal}</strong>
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm text-slate-700">
                <thead className="bg-white border-b border-slate-100 text-xs font-bold uppercase text-slate-400">
                  <tr>
                    <th className="px-6 py-4">{t.comparison.table.opportunityScore}</th>
                    <th className="px-6 py-4">{t.comparison.table.mandi}</th>
                    <th className="px-6 py-4 text-right">{t.comparison.table.price}</th>
                    <th className="px-6 py-4 text-right">{t.comparison.table.distance}</th>
                    <th className="px-6 py-4 text-right">{t.comparison.table.transportCost}</th>
                    <th className="px-6 py-4 text-right">{t.comparison.table.netReturn}</th>
                    <th className="px-6 py-4 text-center">{t.insights.riskCards.volatility}</th>
                    <th className="px-6 py-4 text-center">{t.common.viewDetails}</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {recommendations.map((item) => {
                    const isExpanded = expandedMarketId === item.market_id;
                    const score = item.opportunity_score;
                    const isTop = item.rank === 1;

                    const badgeColor =
                      score >= 75
                        ? 'bg-emerald-100 text-emerald-800 border-emerald-300'
                        : score >= 50
                        ? 'bg-amber-100 text-amber-800 border-amber-300'
                        : 'bg-slate-100 text-slate-700 border-slate-300';

                    return (
                      <React.Fragment key={item.market_id}>
                        <tr
                          className={`transition hover:bg-slate-50/80 ${
                            isTop ? 'bg-emerald-50/30' : ''
                          }`}
                        >
                          {/* Rank & Opportunity Score */}
                          <td className="px-6 py-4 whitespace-nowrap">
                            <div className="flex items-center gap-3">
                              <span
                                className={`w-7 h-7 rounded-full flex items-center justify-center font-extrabold text-xs ${
                                  isTop ? 'bg-emerald-700 text-white shadow-sm' : 'bg-slate-200 text-slate-700'
                                }`}
                              >
                                #{item.rank}
                              </span>
                              <div>
                                <div
                                  className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full border text-xs font-bold ${badgeColor}`}
                                >
                                  {score} / 100
                                </div>
                                <div className="text-[10px] text-slate-400 font-medium mt-0.5">
                                  {score >= 75 ? t.common.highOpportunity : score >= 50 ? t.common.moderateOpportunity : t.common.lowOpportunity}
                                </div>
                              </div>
                            </div>
                          </td>

                          {/* Mandi Name */}
                          <td className="px-6 py-4">
                            <div className="font-bold text-slate-900">{item.market_name}</div>
                            <div className="text-xs text-slate-500">
                              {item.district}, {item.state}
                            </div>
                            {item.forecast_available && (
                              <span className="inline-flex items-center gap-1 text-[10px] font-bold text-blue-700 bg-blue-50 px-2 py-0.5 rounded-md mt-1">
                                <TrendingUp className="w-3 h-3" />
                                {t.comparison.priceTypeForecast}: {formatCurrency(item.forecast_price)}/Qtl
                              </span>
                            )}
                          </td>

                          {/* Modal Price */}
                          <td className="px-6 py-4 text-right">
                            <div className="font-extrabold text-slate-900 text-base">
                              {formatCurrency(item.latest_actual_price)}
                            </div>
                            <div className="text-[11px] text-slate-400">
                              {t.common.date}: {formatDate(item.latest_actual_date)}
                            </div>
                          </td>

                          {/* Distance */}
                          <td className="px-6 py-4 text-right">
                            <div className="font-bold text-slate-800">
                              {item.distance_km} {t.common.km}
                            </div>
                            <div className="text-[10px] text-slate-400 capitalize">
                              {item.distance_source.replace(/_/g, ' ')}
                            </div>
                          </td>

                          {/* Transport Cost */}
                          <td className="px-6 py-4 text-right">
                            <div className="font-bold text-red-600">
                              -{formatCurrency(item.estimated_transport_cost)}
                            </div>
                            <div className="text-[11px] text-slate-400">
                              ₹{item.transport_cost_per_quintal.toFixed(1)}/Qtl
                            </div>
                          </td>

                          {/* Net Farmer Return */}
                          <td className="px-6 py-4 text-right">
                            <div className="font-black text-emerald-800 text-base">
                              {formatCurrency(item.estimated_net_return)}
                            </div>
                            <div className="text-[11px] font-bold text-emerald-600">
                              ₹{item.net_return_per_quintal.toFixed(1)} / Qtl Net
                            </div>
                          </td>

                          {/* Historical Volatility */}
                          <td className="px-6 py-4 text-center">
                            <span
                              className={`inline-block px-2.5 py-1 rounded-lg text-xs font-semibold ${
                                item.volatility_label.includes('Lower') || item.volatility_label.includes('LOW')
                                  ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                                  : item.volatility_label.includes('Moderate') || item.volatility_label.includes('MODERATE')
                                  ? 'bg-amber-50 text-amber-700 border border-amber-200'
                                  : 'bg-red-50 text-red-700 border border-red-200'
                              }`}
                            >
                              {item.volatility_label}
                            </span>
                          </td>

                          {/* Expand / Details */}
                          <td className="px-6 py-4 text-center">
                            <button
                              onClick={() => toggleRowExpansion(item.market_id)}
                              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl border border-slate-200 text-xs font-bold text-slate-700 hover:bg-slate-100 transition min-h-[44px]"
                            >
                              <span>{isExpanded ? t.common.close : t.common.viewDetails}</span>
                              {isExpanded ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
                            </button>
                          </td>
                        </tr>

                        {/* Expandable Itemized Deductions & Risk Breakdown Drawer */}
                        {isExpanded && (
                          <tr className="bg-slate-50/90">
                            <td colSpan={8} className="px-8 py-5 border-y border-slate-200">
                              <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                                {/* Column 1: Itemized Net Realization */}
                                <div className="bg-white border border-slate-200 rounded-2xl p-4 shadow-2xs space-y-2">
                                  <div className="text-xs font-bold text-slate-800 uppercase flex items-center gap-1.5">
                                    <DollarSign className="w-3.5 h-3.5 text-emerald-600" />
                                    <span>{t.comparison.breakdownModalTitle}</span>
                                  </div>
                                  <div className="divide-y divide-slate-100 text-xs">
                                    <div className="flex justify-between py-1.5">
                                      <span className="text-slate-600">{t.comparison.breakdownItems.grossRevenue}</span>
                                      <span className="font-bold text-slate-900">{formatCurrency(item.gross_revenue)}</span>
                                    </div>
                                    <div className="flex justify-between py-1.5 text-red-600">
                                      <span>(-) {t.comparison.breakdownItems.freightDeduction} ({item.distance_km} {t.common.km}):</span>
                                      <span className="font-bold">-{formatCurrency(item.estimated_transport_cost)}</span>
                                    </div>
                                    <div className="flex justify-between py-1.5 text-slate-500">
                                      <span>(-) APMC Cess (~1.5%):</span>
                                      <span>-{formatCurrency(item.gross_revenue * 0.015)}</span>
                                    </div>
                                    <div className="flex justify-between py-1.5 text-slate-500">
                                      <span>(-) Loading (~₹15/qtl):</span>
                                      <span>-{formatCurrency(quantityQuintals * 15.0)}</span>
                                    </div>
                                    <div className="flex justify-between pt-2 text-sm font-black text-emerald-800">
                                      <span>{t.comparison.breakdownItems.netReturn}</span>
                                      <span>{formatCurrency(item.estimated_net_return)}</span>
                                    </div>
                                  </div>
                                </div>

                                {/* Column 2: Opportunity Score Breakdown */}
                                <div className="bg-white border border-slate-200 rounded-2xl p-4 shadow-2xs space-y-2">
                                  <div className="text-xs font-bold text-slate-800 uppercase flex items-center gap-1.5">
                                    <Scale className="w-3.5 h-3.5 text-blue-600" />
                                    <span>{t.comparison.table.opportunityScore} (0–100)</span>
                                  </div>
                                  <div className="space-y-2 text-xs">
                                    <div>
                                      <div className="flex justify-between font-semibold text-slate-700">
                                        <span>{t.comparison.breakdownItems.netReturn}:</span>
                                        <span>{item.score_breakdown.net_return_score_max_60} / 60</span>
                                      </div>
                                      <div className="w-full bg-slate-100 h-2 rounded-full overflow-hidden mt-1">
                                        <div
                                          className="bg-emerald-600 h-full rounded-full"
                                          style={{ width: `${(item.score_breakdown.net_return_score_max_60 / 60) * 100}%` }}
                                        />
                                      </div>
                                    </div>

                                    <div>
                                      <div className="flex justify-between font-semibold text-slate-700">
                                        <span>{t.insights.riskCards.volatility}:</span>
                                        <span>{item.score_breakdown.price_stability_score_max_20} / 20</span>
                                      </div>
                                      <div className="w-full bg-slate-100 h-2 rounded-full overflow-hidden mt-1">
                                        <div
                                          className="bg-blue-600 h-full rounded-full"
                                          style={{ width: `${(item.score_breakdown.price_stability_score_max_20 / 20) * 100}%` }}
                                        />
                                      </div>
                                    </div>

                                    <div>
                                      <div className="flex justify-between font-semibold text-slate-700">
                                        <span>{t.forecasts.badge}:</span>
                                        <span>{item.score_breakdown.data_and_forecast_quality_max_20} / 20</span>
                                      </div>
                                      <div className="w-full bg-slate-100 h-2 rounded-full overflow-hidden mt-1">
                                        <div
                                          className="bg-indigo-600 h-full rounded-full"
                                          style={{ width: `${(item.score_breakdown.data_and_forecast_quality_max_20 / 20) * 100}%` }}
                                        />
                                      </div>
                                    </div>
                                  </div>
                                </div>

                                {/* Column 3: Recommendation Note & Anomaly Check */}
                                <div className="bg-white border border-slate-200 rounded-2xl p-4 shadow-2xs space-y-3">
                                  <div className="text-xs font-bold text-slate-800 uppercase flex items-center gap-1.5">
                                    <Info className="w-3.5 h-3.5 text-amber-600" />
                                    <span>{t.dashboard.anomaly.title}</span>
                                  </div>
                                  <p className="text-xs text-slate-600 leading-relaxed bg-amber-50/50 p-2.5 rounded-xl border border-amber-100">
                                    {item.recommendation_note}
                                  </p>
                                  <div className="pt-1 flex items-center gap-2">
                                    <button
                                      onClick={() => loadAnomalies(item)}
                                      className="w-full py-2.5 px-3 bg-slate-900 hover:bg-slate-800 text-white rounded-xl text-xs font-bold flex items-center justify-center gap-1.5 transition shadow-2xs min-h-[44px]"
                                    >
                                      <AlertTriangle className="w-3.5 h-3.5 text-amber-400" />
                                      <span>{t.dashboard.anomaly.viewAll}</span>
                                    </button>
                                  </div>
                                </div>
                              </div>
                            </td>
                          </tr>
                        )}
                      </React.Fragment>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}

      {/* Anomaly Inspection Modal */}
      {selectedAnomalyMarket && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-xs animate-fadeIn">
          <div className="bg-white border border-slate-200 rounded-3xl max-w-2xl w-full p-6 shadow-2xl space-y-5 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100">
              <div className="flex items-center gap-2">
                <AlertTriangle className="w-5 h-5 text-amber-500" />
                <h3 className="font-extrabold text-slate-900 text-lg">
                  {t.insights.anomalyTitle} — {selectedAnomalyMarket.market_name}
                </h3>
              </div>
              <button
                onClick={() => setSelectedAnomalyMarket(null)}
                className="w-9 h-9 rounded-full bg-slate-100 hover:bg-slate-200 flex items-center justify-center text-slate-500 font-bold transition min-h-[36px] min-w-[36px]"
                aria-label={t.common.close}
              >
                ✕
              </button>
            </div>

            {anomalyLoading ? (
              <div className="py-12 flex flex-col items-center justify-center gap-3 text-slate-400">
                <RefreshCw className="w-6 h-6 animate-spin text-emerald-600" />
                <span className="text-xs font-semibold">{t.common.loading}</span>
              </div>
            ) : anomalyData ? (
              <div className="space-y-4">
                <div className="bg-slate-50 p-3.5 rounded-2xl text-xs text-slate-600 space-y-1">
                  <div className="font-bold text-slate-800">Methodology:</div>
                  <div>{anomalyData.methodology}</div>
                  <div className="font-semibold text-emerald-800 pt-1">
                    {t('insights.anomalySubtitle', {
                      records: formatNumber(anomalyData.total_records_analyzed),
                      anomalies: formatNumber(anomalyData.anomalies_detected_count),
                    })}
                  </div>
                </div>

                {anomalyData.anomalies.length === 0 ? (
                  <div className="p-6 bg-emerald-50 rounded-2xl border border-emerald-200 text-center">
                    <CheckCircle2 className="w-8 h-8 text-emerald-600 mx-auto mb-2" />
                    <h4 className="font-bold text-emerald-900 text-sm">{t.insights.noAnomalies}</h4>
                  </div>
                ) : (
                  <div className="space-y-3">
                    <div className="text-xs font-bold text-slate-700 uppercase">
                      {t.insights.anomalyTitle} ({anomalyData.anomalies.length})
                    </div>
                    <div className="space-y-2.5 max-h-60 overflow-y-auto pr-1">
                      {anomalyData.anomalies.map((anom, idx) => (
                        <div
                          key={idx}
                          className="p-3 bg-white border border-slate-200 rounded-xl flex items-start justify-between gap-3 shadow-2xs"
                        >
                          <div>
                            <div className="flex items-center gap-2">
                              <span
                                className={`px-2 py-0.5 rounded text-[10px] font-extrabold uppercase ${
                                  anom.alert_type === 'Statistical Spike'
                                    ? 'bg-red-100 text-red-800'
                                    : 'bg-blue-100 text-blue-800'
                                }`}
                              >
                                {anom.alert_type}
                              </span>
                              <span className="text-xs font-bold text-slate-800">
                                {formatDate(anom.observation_date)}
                              </span>
                            </div>
                            <p className="text-xs text-slate-600 mt-1.5">
                              {anom.explanation}
                            </p>
                          </div>
                          <div className="text-right shrink-0">
                            <div className="font-extrabold text-slate-900 text-sm">
                              {formatCurrency(anom.modal_price)}
                            </div>
                            <div className="text-[10px] text-slate-400 font-mono">
                              Z: {anom.modified_z_score.toFixed(1)}
                            </div>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            ) : null}

            <div className="pt-2 flex justify-end">
              <button
                onClick={() => setSelectedAnomalyMarket(null)}
                className="px-5 py-2.5 bg-slate-900 hover:bg-slate-800 text-white rounded-xl text-xs font-bold transition min-h-[44px]"
              >
                {t.common.close}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
