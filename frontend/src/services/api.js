const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api';

async function fetchJson(endpoint, options = {}) {
  try {
    const response = await fetch(`${API_BASE_URL}${endpoint}`, {
      headers: {
        'Content-Type': 'application/json',
        ...options.headers,
      },
      ...options,
    });

    if (!response.ok) {
      let errorDetail = `API Error: ${response.status} ${response.statusText}`;
      try {
        const errorJson = await response.json();
        if (errorJson && errorJson.detail) {
          errorDetail = errorJson.detail;
        }
      } catch {
        // ignore json parse error
      }
      throw Object.assign(new Error(errorDetail), { status: response.status });
    }

    return await response.json();
  } catch (err) {
    console.error(`Request to ${endpoint} failed:`, err);
    throw err;
  }
}

export const api = {
  getHealth: () => fetchJson('/health'),
  getCrops: (category = null) => {
    const url = category && category !== 'All' ? `/crops?category=${encodeURIComponent(category)}` : '/crops';
    return fetchJson(url);
  },
  getCropCategories: () => fetchJson('/crops/categories'),
  getCropVarieties: (cropId) => fetchJson(`/crops/${cropId}/varieties`),
  getStates: (cropId = null, variety = null, category = null) => {
    const query = new URLSearchParams();
    if (cropId) query.append('crop_id', cropId);
    if (variety) query.append('variety', variety);
    if (category && category !== 'All') query.append('category', category);
    const qs = query.toString();
    return fetchJson(`/markets/states${qs ? `?${qs}` : ''}`);
  },
  getMarkets: (stateOrFilters = null) => {
    if (typeof stateOrFilters === 'string') {
      const url = stateOrFilters ? `/markets?state=${encodeURIComponent(stateOrFilters)}` : '/markets';
      return fetchJson(url);
    }
    const filters = stateOrFilters || {};
    const query = new URLSearchParams();
    if (filters.state) query.append('state', filters.state);
    if (filters.crop_id) query.append('crop_id', filters.crop_id);
    if (filters.variety) query.append('variety', filters.variety);
    if (filters.category && filters.category !== 'All') query.append('category', filters.category);
    const qs = query.toString();
    return fetchJson(`/markets${qs ? `?${qs}` : ''}`);
  },
  getPrices: (filters = {}) => {
    const query = new URLSearchParams();
    if (filters.crop_id) query.append('crop_id', filters.crop_id);
    if (filters.market_id) query.append('market_id', filters.market_id);
    if (filters.variety) query.append('variety', filters.variety);
    if (filters.state) query.append('state', filters.state);
    if (filters.category && filters.category !== 'All') query.append('category', filters.category);
    if (filters.search) query.append('search', filters.search);
    if (filters.start_date) query.append('start_date', filters.start_date);
    if (filters.end_date) query.append('end_date', filters.end_date);
    if (filters.sort_by) query.append('sort_by', filters.sort_by);
    if (filters.order) query.append('order', filters.order);
    if (filters.limit) query.append('limit', filters.limit);

    const qs = query.toString();
    return fetchJson(`/prices${qs ? `?${qs}` : ''}`);
  },
  getPriceTrends: (filters = {}) => {
    const query = new URLSearchParams();
    if (filters.crop_id) query.append('crop_id', filters.crop_id);
    if (filters.market_id) query.append('market_id', filters.market_id);
    if (filters.variety) query.append('variety', filters.variety);
    if (filters.start_date) query.append('start_date', filters.start_date);
    if (filters.end_date) query.append('end_date', filters.end_date);

    const qs = query.toString();
    return fetchJson(`/prices/trends${qs ? `?${qs}` : ''}`);
  },
  getForecast: (crop_id, market_id, horizon_days = 7, variety = null) => {
    const query = new URLSearchParams({
      crop_id: String(crop_id),
      market_id: String(market_id),
      horizon_days: String(horizon_days),
    });
    if (variety && variety !== 'all') {
      query.append('variety', String(variety));
    }
    return fetchJson(`/forecasts?${query.toString()}`);
  },
  getModelMetrics: (crop_id = null, market_id = null, limit = 200) => {
    const query = new URLSearchParams();
    if (crop_id) query.append('crop_id', String(crop_id));
    if (market_id) query.append('market_id', String(market_id));
    if (limit) query.append('limit', String(limit));
    const qs = query.toString();
    return fetchJson(`/models/metrics${qs ? `?${qs}` : ''}`);
  },
  getInsightsSummary: () => fetchJson('/insights/summary'),
  getAnalystInsights: () => fetchJson('/insights/analyst'),
  compareMarkets: (params = {}) => {
    const query = new URLSearchParams();
    if (params.crop_id) query.append('crop_id', String(params.crop_id));
    if (params.quantity_quintals) query.append('quantity_quintals', String(params.quantity_quintals));
    if (params.origin_market_id) query.append('origin_market_id', String(params.origin_market_id));
    if (params.origin_latitude) query.append('origin_latitude', String(params.origin_latitude));
    if (params.origin_longitude) query.append('origin_longitude', String(params.origin_longitude));
    if (params.cost_per_km) query.append('cost_per_km', String(params.cost_per_km));
    if (params.manual_distance_km !== undefined && params.manual_distance_km !== null && params.manual_distance_km !== '') {
      query.append('manual_distance_km', String(params.manual_distance_km));
    }
    if (params.use_forecast !== undefined) query.append('use_forecast', String(params.use_forecast));
    if (params.forecast_horizon_days) query.append('forecast_horizon_days', String(params.forecast_horizon_days));
    return fetchJson(`/markets/compare?${query.toString()}`);
  },
  calculateNetReturn: (payload) =>
    fetchJson('/markets/net-return', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getMarketOpportunities: (params = {}) => {
    const query = new URLSearchParams();
    if (params.crop_id) query.append('crop_id', String(params.crop_id));
    if (params.quantity_quintals) query.append('quantity_quintals', String(params.quantity_quintals));
    if (params.origin_market_id) query.append('origin_market_id', String(params.origin_market_id));
    if (params.cost_per_km) query.append('cost_per_km', String(params.cost_per_km));
    return fetchJson(`/markets/opportunities?${query.toString()}`);
  },
  getMarketRisk: (crop_id, market_id, window_days = 30, variety = null) => {
    const query = new URLSearchParams({
      crop_id: String(crop_id),
      market_id: String(market_id),
      window_days: String(window_days),
    });
    if (variety && variety !== 'all') query.append('variety', String(variety));
    return fetchJson(`/markets/risk?${query.toString()}`);
  },
  getPriceAnomalies: (crop_id, market_id, window_size = 21, z_threshold = 2.5, variety = null) => {
    const query = new URLSearchParams({
      crop_id: String(crop_id),
      market_id: String(market_id),
      window_size: String(window_size),
      z_threshold: String(z_threshold),
    });
    if (variety && variety !== 'all') query.append('variety', String(variety));
    return fetchJson(`/insights/anomalies?${query.toString()}`);
  },
  triggerDataImport: (payload = {}) =>
    fetchJson('/admin/data/import', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  triggerModelTrain: (payload = {}) =>
    fetchJson('/admin/models/train', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  queryAssistant: (payload) =>
    fetchJson('/assistant/query', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getApproximateLocation: () => fetchJson('/location/approximate'),
};
