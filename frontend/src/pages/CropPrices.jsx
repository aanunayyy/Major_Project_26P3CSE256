import React, { useState, useEffect, useMemo } from 'react';
import {
  Sprout,
  Filter,
  Store,
  Calendar,
  ArrowUpDown,
  RefreshCw,
  AlertCircle,
  Search,
  LayoutGrid,
  List,
  MapPin,
  TrendingUp,
  Tag,
  ChevronDown,
  ChevronUp,
  ChevronLeft,
  ChevronRight,
  SlidersHorizontal,
  X,
  Compass,
  FileSpreadsheet,
} from 'lucide-react';
import { api } from '../services/api';
import { useLanguage } from '../context/LanguageContext';
import { useLocation } from '../context/LocationContext';
import EmptyState from '../components/EmptyState';

export default function CropPrices() {
  const { t, language, getCropName, getCategoryName, formatCurrency, formatDate, formatNumber } = useLanguage();
  const { location } = useLocation();

  const [prices, setPrices] = useState([]);
  const [crops, setCrops] = useState([]);
  const [markets, setMarkets] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  // Filters State
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedCrop, setSelectedCrop] = useState('');
  const [selectedState, setSelectedState] = useState('');
  const [selectedMarket, setSelectedMarket] = useState('');
  const [selectedCategory, setSelectedCategory] = useState('All');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [sortBy, setSortBy] = useState('dateDesc');

  // UI State
  const [viewMode, setViewMode] = useState('cards'); // 'cards' | 'table'
  const [expandedCards, setExpandedCards] = useState({});
  const [currentPage, setCurrentPage] = useState(1);
  const [itemsPerPage, setItemsPerPage] = useState(12);

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [cropsRes, marketsRes, pricesRes] = await Promise.all([
        api.getCrops(),
        api.getMarkets(),
        api.getPrices({ limit: 1000 }),
      ]);
      setCrops(cropsRes || []);
      setMarkets(marketsRes || []);
      setPrices(pricesRes || []);
    } catch (err) {
      console.error('Failed to load crop prices:', err);
      setError(t.common.error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  // Compute latest observation date dynamically from records
  const latestObservationDate = useMemo(() => {
    if (!prices || prices.length === 0) return null;
    let maxDate = prices[0].observation_date;
    for (let i = 1; i < prices.length; i++) {
      if (prices[i].observation_date > maxDate) {
        maxDate = prices[i].observation_date;
      }
    }
    return maxDate;
  }, [prices]);

  // Distinct Indian states from markets and prices
  const availableStates = useMemo(() => {
    const statesSet = new Set();
    markets.forEach((m) => m.state && statesSet.add(m.state.trim()));
    prices.forEach((p) => p.market_state && statesSet.add(p.market_state.trim()));
    return Array.from(statesSet).sort();
  }, [markets, prices]);

  // Mandis filtered by selected state
  const filteredMarketOptions = useMemo(() => {
    if (!selectedState) return markets;
    return markets.filter(
      (m) => m.state && m.state.trim().toLowerCase() === selectedState.trim().toLowerCase()
    );
  }, [markets, selectedState]);

  // Categories extracted from crops
  const categories = useMemo(() => {
    const cats = new Set(crops.map((c) => c.category).filter(Boolean));
    return ['All', ...Array.from(cats).sort()];
  }, [crops]);

  // Detected state matching one of the available states
  const detectedStateMatch = useMemo(() => {
    if (!location?.region || !availableStates.length) return null;
    const userRegion = location.region.trim().toLowerCase();
    return availableStates.find((st) => st.toLowerCase() === userRegion) || null;
  }, [location, availableStates]);

  // Active filters count
  const activeFiltersCount = useMemo(() => {
    let count = 0;
    if (searchQuery.trim()) count++;
    if (selectedCrop) count++;
    if (selectedState) count++;
    if (selectedMarket) count++;
    if (selectedCategory !== 'All') count++;
    if (startDate) count++;
    if (endDate) count++;
    return count;
  }, [searchQuery, selectedCrop, selectedState, selectedMarket, selectedCategory, startDate, endDate]);

  const handleClearFilters = () => {
    setSearchQuery('');
    setSelectedCrop('');
    setSelectedState('');
    setSelectedMarket('');
    setSelectedCategory('All');
    setStartDate('');
    setEndDate('');
    setCurrentPage(1);
  };

  // Reset to page 1 whenever any filter changes
  useEffect(() => {
    setCurrentPage(1);
  }, [searchQuery, selectedCrop, selectedState, selectedMarket, selectedCategory, startDate, endDate, sortBy]);

  // Filtered and Sorted Records
  const filteredPrices = useMemo(() => {
    return prices.filter((p) => {
      // Crop filter
      if (selectedCrop && String(p.crop_id) !== String(selectedCrop)) {
        return false;
      }
      // State filter
      if (selectedState && p.market_state?.trim().toLowerCase() !== selectedState.trim().toLowerCase()) {
        return false;
      }
      // Mandi filter
      if (selectedMarket && String(p.market_id) !== String(selectedMarket)) {
        return false;
      }
      // Category filter
      if (selectedCategory !== 'All') {
        const cropObj = crops.find((c) => c.id === p.crop_id);
        if (cropObj?.category !== selectedCategory) {
          return false;
        }
      }
      // Date range filter
      if (startDate && p.observation_date < startDate) {
        return false;
      }
      if (endDate && p.observation_date > endDate) {
        return false;
      }
      // Search query
      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase();
        const matchCrop = p.crop_name?.toLowerCase().includes(q);
        const matchMarket = p.market_name?.toLowerCase().includes(q);
        const matchState = p.market_state?.toLowerCase().includes(q);
        const matchDistrict = p.market_district?.toLowerCase().includes(q);
        const matchVariety = p.variety?.toLowerCase().includes(q);
        if (!matchCrop && !matchMarket && !matchState && !matchDistrict && !matchVariety) {
          return false;
        }
      }
      return true;
    }).sort((a, b) => {
      switch (sortBy) {
        case 'priceDesc':
          return (b.modal_price || 0) - (a.modal_price || 0);
        case 'priceAsc':
          return (a.modal_price || 0) - (b.modal_price || 0);
        case 'dateDesc':
          return new Date(b.observation_date) - new Date(a.observation_date);
        case 'dateAsc':
          return new Date(a.observation_date) - new Date(b.observation_date);
        case 'nameAsc':
          return (a.crop_name || '').localeCompare(b.crop_name || '');
        default:
          return new Date(b.observation_date) - new Date(a.observation_date);
      }
    });
  }, [prices, crops, selectedCrop, selectedState, selectedMarket, selectedCategory, startDate, endDate, searchQuery, sortBy]);

  // Pagination Calculations
  const totalRecords = filteredPrices.length;
  const totalPages = Math.ceil(totalRecords / itemsPerPage) || 1;
  const startIndex = (currentPage - 1) * itemsPerPage;
  const endIndex = Math.min(startIndex + itemsPerPage, totalRecords);
  const paginatedPrices = filteredPrices.slice(startIndex, endIndex);

  const toggleSpecs = (id) => {
    setExpandedCards((prev) => ({
      ...prev,
      [id]: !prev[id],
    }));
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-10">
      {/* 1. Header & Summary Bar */}
      <div className="bg-white border border-slate-200/90 rounded-3xl p-6 sm:p-8 shadow-xs">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6">
          <div className="space-y-2">
            <div className="inline-flex items-center gap-2 px-3 py-1 bg-emerald-50 border border-emerald-200/90 text-emerald-900 text-xs font-black rounded-full uppercase tracking-wider">
              <Sprout className="w-3.5 h-3.5 text-emerald-700" />
              <span>{t.cropPrices.badge}</span>
            </div>
            <h1 className="text-2xl sm:text-3xl lg:text-4xl font-black text-slate-900 tracking-tight">
              {t.cropPrices.title}
            </h1>
            <p className="text-sm text-slate-600 max-w-2xl leading-relaxed">
              {t.cropPrices.subtitle}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            {/* Dynamic Latest Observation Date Badge */}
            {latestObservationDate && (
              <div className="flex items-center gap-2 px-4 py-2 bg-slate-50 border border-slate-200 rounded-2xl text-xs font-semibold text-slate-700">
                <Calendar className="w-4 h-4 text-emerald-700 shrink-0" />
                <div>
                  <span className="text-[10px] uppercase font-bold text-slate-400 block">
                    {t.cropPrices.lastUpdated}
                  </span>
                  <span className="font-bold text-slate-900">
                    {formatDate(latestObservationDate)}
                  </span>
                </div>
              </div>
            )}

            {/* Quick Refresh Button */}
            <button
              onClick={loadData}
              disabled={loading}
              className="inline-flex items-center gap-2 px-4 py-2.5 bg-emerald-800 hover:bg-emerald-900 text-white rounded-2xl text-xs sm:text-sm font-bold shadow-xs transition disabled:opacity-50 min-h-[44px]"
              title={t.common.refresh}
            >
              <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
              <span>{loading ? t.common.loading : t.common.refresh}</span>
            </button>
          </div>
        </div>

        {/* Location-Based Quick Filter Chip */}
        {detectedStateMatch && (
          <div className="mt-5 pt-4 border-t border-slate-100 flex items-center justify-between flex-wrap gap-2">
            <div className="flex items-center gap-2 text-xs text-slate-600">
              <Compass className="w-4 h-4 text-emerald-700 shrink-0" />
              <span>
                {language === 'hi' ? 'अनुमानित स्थान आधारित मंडी खोज:' : 'Location-based quick discovery:'}
              </span>
              <button
                onClick={() => {
                  if (selectedState === detectedStateMatch) {
                    setSelectedState('');
                  } else {
                    setSelectedState(detectedStateMatch);
                    setSelectedMarket('');
                  }
                }}
                className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-bold transition border ${
                  selectedState === detectedStateMatch
                    ? 'bg-emerald-800 text-white border-emerald-800 shadow-2xs'
                    : 'bg-emerald-50 text-emerald-900 border-emerald-200 hover:bg-emerald-100'
                }`}
              >
                <MapPin className="w-3.5 h-3.5" />
                <span>
                  {t.cropPrices.nearbyStateFilter.replace('{state}', detectedStateMatch)}
                </span>
                {selectedState === detectedStateMatch && <X className="w-3 h-3 ml-1" />}
              </button>
            </div>
          </div>
        )}
      </div>

      {/* 2. Search & Filter Toolbar */}
      <div className="bg-white border border-slate-200/90 rounded-3xl p-5 sm:p-6 shadow-xs space-y-4">
        {/* Top Row: Search Input & Category Pills */}
        <div className="space-y-3">
          <div className="relative">
            <Search className="w-4 h-4 text-slate-400 absolute left-4 top-3.5" />
            <input
              type="text"
              placeholder={t.cropPrices.searchPlaceholder}
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-11 pr-10 py-2.5 bg-slate-50 border border-slate-300 rounded-2xl text-sm font-medium text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-emerald-700 focus:bg-white transition min-h-[44px]"
            />
            {searchQuery && (
              <button
                onClick={() => setSearchQuery('')}
                className="absolute right-3 top-3 text-slate-400 hover:text-slate-600 p-1"
              >
                <X className="w-4 h-4" />
              </button>
            )}
          </div>

          {/* Category Filter Pills */}
          {categories.length > 1 && (
            <div className="flex flex-wrap items-center gap-2 pt-1">
              <span className="text-xs font-bold text-slate-500 mr-1 flex items-center gap-1">
                <Tag className="w-3.5 h-3.5 text-slate-400" />
                {t.cropPrices.categoryFilter}
              </span>
              {categories.map((cat) => (
                <button
                  key={cat}
                  onClick={() => setSelectedCategory(cat)}
                  className={`px-3 py-1 rounded-xl text-xs font-bold transition min-h-[32px] ${
                    selectedCategory === cat
                      ? 'bg-emerald-800 text-white shadow-2xs'
                      : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                  }`}
                >
                  {cat === 'All' ? (language === 'hi' ? 'सभी वर्ग' : 'All Categories') : getCategoryName(cat)}
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Dropdowns Row: State, Mandi, Crop, Date Range, Sort By */}
        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3 pt-2 border-t border-slate-100">
          {/* State Filter */}
          <div>
            <label className="block text-[11px] font-bold text-slate-600 uppercase mb-1">
              {t.cropPrices.stateFilter}
            </label>
            <select
              value={selectedState}
              onChange={(e) => {
                setSelectedState(e.target.value);
                setSelectedMarket(''); // Reset mandi selection when state changes
              }}
              className="w-full px-3 py-2 bg-slate-50 border border-slate-300 rounded-xl text-xs sm:text-sm font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-emerald-700 min-h-[40px]"
            >
              <option value="">{t.cropPrices.allStates} ({availableStates.length})</option>
              {availableStates.map((st) => (
                <option key={st} value={st}>
                  {st}
                </option>
              ))}
            </select>
          </div>

          {/* Mandi Filter */}
          <div>
            <label className="block text-[11px] font-bold text-slate-600 uppercase mb-1">
              {t.cropPrices.mandiFilter}
            </label>
            <select
              value={selectedMarket}
              onChange={(e) => setSelectedMarket(e.target.value)}
              className="w-full px-3 py-2 bg-slate-50 border border-slate-300 rounded-xl text-xs sm:text-sm font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-emerald-700 min-h-[40px]"
            >
              <option value="">{t.cropPrices.allMandis} ({filteredMarketOptions.length})</option>
              {filteredMarketOptions.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name} ({m.state})
                </option>
              ))}
            </select>
          </div>

          {/* Crop Selector */}
          <div>
            <label className="block text-[11px] font-bold text-slate-600 uppercase mb-1">
              {t.common.crop}
            </label>
            <select
              value={selectedCrop}
              onChange={(e) => setSelectedCrop(e.target.value)}
              className="w-full px-3 py-2 bg-slate-50 border border-slate-300 rounded-xl text-xs sm:text-sm font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-emerald-700 min-h-[40px]"
            >
              <option value="">{t.common.allCrops} ({crops.length})</option>
              {crops.map((c) => (
                <option key={c.id} value={c.id}>
                  {getCropName(c.name)}
                </option>
              ))}
            </select>
          </div>

          {/* Start Date */}
          <div>
            <label className="block text-[11px] font-bold text-slate-600 uppercase mb-1">
              {t.cropPrices.startDate}
            </label>
            <input
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              className="w-full px-3 py-2 bg-slate-50 border border-slate-300 rounded-xl text-xs sm:text-sm font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-emerald-700 min-h-[40px]"
            />
          </div>

          {/* End Date */}
          <div>
            <label className="block text-[11px] font-bold text-slate-600 uppercase mb-1">
              {t.cropPrices.endDate}
            </label>
            <input
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              className="w-full px-3 py-2 bg-slate-50 border border-slate-300 rounded-xl text-xs sm:text-sm font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-emerald-700 min-h-[40px]"
            />
          </div>

          {/* Sort By */}
          <div>
            <label className="block text-[11px] font-bold text-slate-600 uppercase mb-1">
              {t.cropPrices.sortBy}
            </label>
            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value)}
              className="w-full px-3 py-2 bg-slate-50 border border-slate-300 rounded-xl text-xs sm:text-sm font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-emerald-700 min-h-[40px]"
            >
              <option value="dateDesc">{t.cropPrices.sortOptions.dateDesc}</option>
              <option value="dateAsc">{t.cropPrices.sortOptions.dateAsc}</option>
              <option value="priceDesc">{t.cropPrices.sortOptions.priceDesc}</option>
              <option value="priceAsc">{t.cropPrices.sortOptions.priceAsc}</option>
              <option value="nameAsc">{t.cropPrices.sortOptions.nameAsc}</option>
            </select>
          </div>
        </div>

        {/* Status & Control Bar: Active filters, Clear button, View Toggle */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-3 border-t border-slate-100">
          <div className="flex items-center gap-3 flex-wrap">
            <span className="text-xs font-bold text-slate-600">
              {totalRecords > 0
                ? t.cropPrices.pagination.showingRange
                    .replace('{start}', formatNumber(startIndex + 1))
                    .replace('{end}', formatNumber(endIndex))
                    .replace('{total}', formatNumber(totalRecords))
                : t('cropPrices.showingCount', { count: 0 })}
            </span>
            {activeFiltersCount > 0 && (
              <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-bold bg-amber-50 text-amber-800 border border-amber-200">
                <SlidersHorizontal className="w-3 h-3" />
                {activeFiltersCount} {language === 'hi' ? 'सक्रिय फ़िल्टर' : 'active filters'}
              </span>
            )}
            {activeFiltersCount > 0 && (
              <button
                onClick={handleClearFilters}
                className="text-xs font-bold text-emerald-800 hover:text-emerald-950 underline inline-flex items-center gap-1"
              >
                <X className="w-3.5 h-3.5" />
                <span>{t.cropPrices.clearFilters}</span>
              </button>
            )}
          </div>

          {/* View Toggle (Cards vs Table) & Page Size */}
          <div className="flex items-center gap-2 self-end sm:self-auto">
            <div className="flex rounded-xl bg-slate-100 p-0.5 border border-slate-200">
              <button
                onClick={() => setViewMode('cards')}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold transition ${
                  viewMode === 'cards'
                    ? 'bg-white text-emerald-900 shadow-2xs font-black'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                <LayoutGrid className="w-3.5 h-3.5" />
                <span>{t.cropPrices.cardView}</span>
              </button>
              <button
                onClick={() => setViewMode('table')}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold transition ${
                  viewMode === 'table'
                    ? 'bg-white text-emerald-900 shadow-2xs font-black'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                <List className="w-3.5 h-3.5" />
                <span>{t.cropPrices.tableView}</span>
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Error Alert */}
      {error && (
        <div className="p-4 rounded-2xl bg-red-50 border border-red-200 text-red-900 text-sm flex items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <AlertCircle className="w-5 h-5 text-red-600 shrink-0" />
            <span>{error}</span>
          </div>
          <button
            onClick={loadData}
            className="px-3 py-1 bg-red-600 hover:bg-red-700 text-white rounded-lg text-xs font-bold transition"
          >
            {t.common.refresh}
          </button>
        </div>
      )}

      {/* 3. Main Data Content (Loading Skeleton / Empty State / Cards / Table) */}
      {loading ? (
        /* Loading Skeleton */
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
          {[1, 2, 3, 4, 5, 6, 7, 8].map((n) => (
            <div
              key={n}
              className="bg-white border border-slate-200/80 rounded-2xl p-5 shadow-2xs animate-pulse space-y-4"
            >
              <div className="flex justify-between items-start">
                <div className="space-y-2">
                  <div className="h-5 w-24 bg-slate-200 rounded-md" />
                  <div className="h-3 w-32 bg-slate-100 rounded-md" />
                </div>
                <div className="h-5 w-16 bg-slate-100 rounded-md" />
              </div>
              <div className="h-16 bg-slate-100 rounded-xl" />
              <div className="h-8 bg-slate-100 rounded-lg" />
              <div className="h-6 bg-slate-50 rounded-md" />
            </div>
          ))}
        </div>
      ) : totalRecords === 0 ? (
        /* Empty State */
        <EmptyState
          title={t.cropPrices.noResultsTitle}
          description={t.cropPrices.noResultsDesc}
          icon={Sprout}
          actionText={t.cropPrices.resetFilters}
          onAction={handleClearFilters}
        />
      ) : viewMode === 'cards' ? (
        /* Compact, Uniform Cards Grid */
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
          {paginatedPrices.map((p) => {
            const isExpanded = !!expandedCards[p.id];
            const spread = (p.max_price != null && p.min_price != null)
              ? Math.max(0, p.max_price - p.min_price)
              : 0;

            return (
              <div
                key={p.id}
                className="bg-white border border-slate-200/90 hover:border-emerald-300 rounded-2xl p-4 sm:p-5 shadow-2xs hover:shadow-xs transition duration-200 flex flex-col justify-between"
              >
                <div className="space-y-3">
                  {/* Card Header: Crop name, Category, Market, Observation date */}
                  <div className="flex items-start justify-between gap-2 pb-2.5 border-b border-slate-100">
                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5 flex-wrap">
                        <h3 className="font-black text-slate-900 text-base truncate">
                          {getCropName(p.crop_name)}
                        </h3>
                      </div>
                      <div className="text-xs text-slate-500 flex items-center gap-1 mt-1 truncate">
                        <MapPin className="w-3.5 h-3.5 text-emerald-700 shrink-0" />
                        <span className="truncate font-medium">
                          {p.market_name}, {p.market_state}
                        </span>
                      </div>
                    </div>
                    <div className="text-right shrink-0">
                      <span className="text-[10px] font-bold text-slate-500 bg-slate-100 px-2 py-0.5 rounded-md inline-block">
                        {formatDate(p.observation_date)}
                      </span>
                    </div>
                  </div>

                  {/* Price Section: Prominent Modal Price */}
                  <div className="bg-emerald-50/70 border border-emerald-100/90 p-3 rounded-xl flex items-baseline justify-between">
                    <div>
                      <span className="text-[10px] uppercase font-bold text-emerald-800 tracking-wider block">
                        {t.cropPrices.modalPrice}
                      </span>
                      <div className="text-2xl font-black text-emerald-950">
                        {formatCurrency(p.modal_price)}
                      </div>
                    </div>
                    <div className="text-right text-[11px] text-emerald-800 font-bold">
                      {t.common.inrQuintal}
                    </div>
                  </div>

                  {/* Min / Max Band & Spread */}
                  <div className="bg-slate-50 border border-slate-100 rounded-xl p-2.5 space-y-1.5 text-xs">
                    <div className="flex items-center justify-between font-semibold text-slate-700">
                      <span>{t.cropPrices.priceRange}:</span>
                      <span className="text-slate-900 font-bold">
                        {formatCurrency(p.min_price)} – {formatCurrency(p.max_price)}
                      </span>
                    </div>
                    <div className="flex items-center justify-between text-[11px] text-slate-500 border-t border-slate-200/60 pt-1">
                      <span>{t.cropPrices.spread}:</span>
                      <span className="font-bold text-slate-800">
                        {formatCurrency(spread)}
                      </span>
                    </div>
                  </div>

                  {/* Collapsible Specifications Drawer / Accordion */}
                  {isExpanded && (
                    <div className="bg-slate-50/90 border border-slate-200/80 rounded-xl p-3 text-xs space-y-2 animate-fadeIn">
                      <div className="flex justify-between items-center text-slate-600">
                        <span className="font-semibold">{t.cropPrices.tableHeaders.variety}:</span>
                        <span className="font-bold text-slate-800">{p.variety || 'FAQ'}</span>
                      </div>
                      <div className="flex justify-between items-center text-slate-600">
                        <span className="font-semibold">Grade:</span>
                        <span className="font-bold text-slate-800">{p.grade || 'Standard'}</span>
                      </div>
                      <div className="flex justify-between items-center text-slate-600">
                        <span className="font-semibold">{t.cropPrices.tableHeaders.arrivals}:</span>
                        <span className="font-bold text-slate-800">
                          {p.arrival_qty_tonnes ? `${p.arrival_qty_tonnes} T` : '—'}
                        </span>
                      </div>
                      <div className="flex justify-between items-center text-slate-600 pt-1 border-t border-slate-200/50">
                        <span className="font-semibold">{language === 'hi' ? 'स्रोत:' : 'Source:'}</span>
                        <span className="font-bold text-emerald-800">{p.source || 'Agmarknet'}</span>
                      </div>
                    </div>
                  )}
                </div>

                {/* Card Footer: Accordion Toggle */}
                <div className="pt-3 mt-3 border-t border-slate-100 flex items-center justify-between text-xs">
                  <span className="text-[11px] text-slate-400 font-semibold">
                    {p.variety || 'FAQ'}
                  </span>
                  <button
                    onClick={() => toggleSpecs(p.id)}
                    className="inline-flex items-center gap-1 text-emerald-800 hover:text-emerald-950 font-bold transition text-xs py-1 px-2 rounded-lg hover:bg-emerald-50"
                  >
                    <span>{isExpanded ? t.cropPrices.hideSpecs : t.cropPrices.viewSpecs}</span>
                    {isExpanded ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      ) : (
        /* Table View */
        <div className="bg-white border border-slate-200/90 rounded-3xl shadow-xs overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm text-slate-700">
              <thead className="bg-slate-50 text-[11px] font-bold uppercase text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="py-3.5 px-5">{t.cropPrices.tableHeaders.crop}</th>
                  <th className="py-3.5 px-5">{t.cropPrices.tableHeaders.marketState}</th>
                  <th className="py-3.5 px-5">{t.cropPrices.tableHeaders.date}</th>
                  <th className="py-3.5 px-5 text-right">Min (₹)</th>
                  <th className="py-3.5 px-5 text-right">Max (₹)</th>
                  <th className="py-3.5 px-5 text-right">{t.cropPrices.tableHeaders.modalPrice}</th>
                  <th className="py-3.5 px-5 text-right">{t.cropPrices.spread}</th>
                  <th className="py-3.5 px-5 text-center">{t.cropPrices.tableHeaders.variety}</th>
                  <th className="py-3.5 px-5 text-center">{t.cropPrices.tableHeaders.arrivals}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {paginatedPrices.map((p) => {
                  const spread = (p.max_price != null && p.min_price != null)
                    ? Math.max(0, p.max_price - p.min_price)
                    : 0;

                  return (
                    <tr key={p.id} className="hover:bg-emerald-50/40 transition">
                      <td className="py-3.5 px-5 font-bold text-slate-900">
                        {getCropName(p.crop_name)}
                      </td>
                      <td className="py-3.5 px-5">
                        <div className="font-semibold text-slate-800">{p.market_name}</div>
                        <div className="text-xs text-slate-400">{p.market_district}, {p.market_state}</div>
                      </td>
                      <td className="py-3.5 px-5 text-xs text-slate-600 whitespace-nowrap">
                        {formatDate(p.observation_date)}
                      </td>
                      <td className="py-3.5 px-5 text-right font-medium text-slate-700">
                        {formatCurrency(p.min_price)}
                      </td>
                      <td className="py-3.5 px-5 text-right font-medium text-slate-700">
                        {formatCurrency(p.max_price)}
                      </td>
                      <td className="py-3.5 px-5 text-right font-black text-emerald-800 text-base">
                        {formatCurrency(p.modal_price)}
                      </td>
                      <td className="py-3.5 px-5 text-right text-xs font-semibold text-slate-600">
                        {formatCurrency(spread)}
                      </td>
                      <td className="py-3.5 px-5 text-center text-xs text-slate-600">
                        {p.variety || 'FAQ'}
                      </td>
                      <td className="py-3.5 px-5 text-center text-xs text-slate-600">
                        {p.arrival_qty_tonnes ? `${p.arrival_qty_tonnes} T` : '—'}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* 4. Client-Side Pagination Bar */}
      {totalPages > 1 && (
        <div className="bg-white border border-slate-200/90 rounded-2xl p-4 shadow-xs flex flex-col sm:flex-row items-center justify-between gap-4">
          <div className="text-xs font-bold text-slate-600">
            {t.cropPrices.pagination.page
              .replace('{current}', formatNumber(currentPage))
              .replace('{total}', formatNumber(totalPages))}
          </div>

          <div className="flex items-center gap-1.5">
            <button
              onClick={() => {
                setCurrentPage((p) => Math.max(1, p - 1));
                window.scrollTo({ top: 0, behavior: 'smooth' });
              }}
              disabled={currentPage === 1}
              className="inline-flex items-center gap-1 px-3 py-2 bg-slate-100 hover:bg-slate-200 disabled:opacity-40 text-slate-700 rounded-xl text-xs font-bold transition min-h-[38px]"
            >
              <ChevronLeft className="w-4 h-4" />
              <span>{t.cropPrices.pagination.prev}</span>
            </button>

            {/* Page number buttons */}
            <div className="flex items-center gap-1">
              {Array.from({ length: totalPages }, (_, i) => i + 1)
                .filter((p) => {
                  return (
                    p === 1 ||
                    p === totalPages ||
                    (p >= currentPage - 1 && p <= currentPage + 1)
                  );
                })
                .map((p, idx, arr) => {
                  const showEllipsisBefore = idx > 0 && p - arr[idx - 1] > 1;
                  return (
                    <React.Fragment key={p}>
                      {showEllipsisBefore && (
                        <span className="px-2 text-slate-400 text-xs">...</span>
                      )}
                      <button
                        onClick={() => {
                          setCurrentPage(p);
                          window.scrollTo({ top: 0, behavior: 'smooth' });
                        }}
                        className={`w-9 h-9 rounded-xl text-xs font-bold transition ${
                          currentPage === p
                            ? 'bg-emerald-800 text-white shadow-2xs'
                            : 'bg-slate-50 text-slate-700 hover:bg-slate-200'
                        }`}
                      >
                        {formatNumber(p)}
                      </button>
                    </React.Fragment>
                  );
                })}
            </div>

            <button
              onClick={() => {
                setCurrentPage((p) => Math.min(totalPages, p + 1));
                window.scrollTo({ top: 0, behavior: 'smooth' });
              }}
              disabled={currentPage === totalPages}
              className="inline-flex items-center gap-1 px-3 py-2 bg-slate-100 hover:bg-slate-200 disabled:opacity-40 text-slate-700 rounded-xl text-xs font-bold transition min-h-[38px]"
            >
              <span>{t.cropPrices.pagination.next}</span>
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>

          {/* Items Per Page Selector */}
          <div className="flex items-center gap-2 text-xs text-slate-500">
            <span>{language === 'hi' ? 'प्रति पृष्ठ:' : 'Per page:'}</span>
            <select
              value={itemsPerPage}
              onChange={(e) => {
                setItemsPerPage(Number(e.target.value));
                setCurrentPage(1);
              }}
              className="px-2 py-1 bg-slate-50 border border-slate-300 rounded-lg text-xs font-bold text-slate-700"
            >
              <option value={12}>12</option>
              <option value={24}>24</option>
              <option value={48}>48</option>
            </select>
          </div>
        </div>
      )}
    </div>
  );
}
