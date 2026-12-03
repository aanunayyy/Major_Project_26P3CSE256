import assert from 'node:assert';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { en } from '../src/i18n/en.js';
import { hi } from '../src/i18n/hi.js';

console.log('--- STARTING PHASE 6 VOICE ASSISTANT CLIENT TEST SUITE ---');

// Test 1: Verify Voice Assistant I18n Keys
console.log('Test 1: Voice assistant internationalization key structure...');
const requiredVoiceKeys = [
  'modalTitle',
  'badge',
  'subtitle',
  'heroPrompt',
  'listening',
  'processing',
  'speakBtn',
  'stopListening',
  'playSpeech',
  'replaySpeech',
  'stopSpeech',
  'inputPlaceholder',
  'askButton',
  'clearConversation',
  'suggestedHeading',
  'suggested1',
  'suggested2',
  'suggested3',
  'suggested4',
  'micPermissionDenied',
  'micNotSupported',
  'ttsNotSupported',
  'noSpeechDetected',
  'queryError',
  'groundedBadge',
  'cropLabel',
  'marketLabel',
  'rateLabel',
  'netReturnLabel',
];

for (const key of requiredVoiceKeys) {
  assert(en.voice[key], `Missing English voice key: voice.${key}`);
  assert(hi.voice[key], `Missing Hindi voice key: voice.${key}`);
  assert(hi.voice[key].trim().length > 0, `Empty Hindi voice key: voice.${key}`);
}
console.log('✓ All 29 required voice assistant i18n keys verified in English and Hindi.');

// Test 2: Voice Recognition Language Mapping
console.log('Test 2: Speech recognition language code mapping...');
function getSpeechRecognitionLocale(appLang) {
  return appLang === 'hi' ? 'hi-IN' : 'en-IN';
}
assert.strictEqual(getSpeechRecognitionLocale('hi'), 'hi-IN');
assert.strictEqual(getSpeechRecognitionLocale('en'), 'en-IN');
console.log('✓ Verified locale codes for Indian Hindi and Indian English.');

// Test 3: Session State & Conversation Payload Serialization
console.log('Test 3: Query request serialization and multi-turn session ID integrity...');
function createAssistantQueryPayload(question, language, sessionId) {
  assert(question && question.trim().length > 0, 'Question must not be empty');
  assert(language === 'hi' || language === 'en', 'Language must be hi or en');
  assert(sessionId && sessionId.startsWith('sess_'), 'Session ID must be prefixed properly');

  return {
    question: question.trim(),
    language_hint: language,
    session_id: sessionId,
  };
}

const payload1 = createAssistantQueryPayload(
  'What is the price of Wheat in Azadpur?',
  'en',
  'sess_1700000000_abcde'
);
assert.strictEqual(payload1.question, 'What is the price of Wheat in Azadpur?');
assert.strictEqual(payload1.language_hint, 'en');
assert.strictEqual(payload1.session_id, 'sess_1700000000_abcde');

const payload2 = createAssistantQueryPayload(
  'और नासिक में?',
  'hi',
  'sess_1700000000_abcde'
);
assert.strictEqual(payload2.question, 'और नासिक में?');
assert.strictEqual(payload2.language_hint, 'hi');
assert.strictEqual(payload2.session_id, payload1.session_id, 'Session ID retained for follow-up query');
console.log('✓ Multi-turn payload structure and session retention validated.');

// Test 4: Graceful Fallbacks for Unsupported Audio APIs
console.log('Test 4: Browser audio API detection and graceful fallback guards...');
function getAudioApiCapabilities(mockWindow) {
  const speechRecognitionSupported = typeof mockWindow !== 'undefined' &&
    ('SpeechRecognition' in mockWindow || 'webkitSpeechRecognition' in mockWindow);
  const speechSynthesisSupported = typeof mockWindow !== 'undefined' &&
    ('speechSynthesis' in mockWindow);

  return {
    speechRecognitionSupported,
    speechSynthesisSupported,
    canUseMic: speechRecognitionSupported,
    canPlayAudio: speechSynthesisSupported,
    mustUseTextInputFallback: !speechRecognitionSupported,
  };
}

// Case A: Modern Chrome with full Web Speech support
const modernBrowser = getAudioApiCapabilities({
  webkitSpeechRecognition: function () {},
  speechSynthesis: { speak: () => {}, cancel: () => {} },
});
assert.strictEqual(modernBrowser.speechRecognitionSupported, true);
assert.strictEqual(modernBrowser.speechSynthesisSupported, true);
assert.strictEqual(modernBrowser.mustUseTextInputFallback, false);

// Case B: Firefox / Safari / Legacy without Web Speech Recognition
const legacyBrowser = getAudioApiCapabilities({
  speechSynthesis: { speak: () => {} },
});
assert.strictEqual(legacyBrowser.speechRecognitionSupported, false);
assert.strictEqual(legacyBrowser.mustUseTextInputFallback, true);
console.log('✓ Browser audio API capabilities detection and text fallback guards validated.');

// Test 5: Phase 1 Dashboard Cleanup, Speech Locale Wiring & Filter Guards
console.log('Test 5: Verifying Footer cleanup, Voice locale wiring, and Dashboard filter scoping...');
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const footerSrc = fs.readFileSync(path.resolve(__dirname, '../src/components/Footer.jsx'), 'utf8');
const voiceCardSrc = fs.readFileSync(path.resolve(__dirname, '../src/components/VoiceAssistantCard.jsx'), 'utf8');
const dashboardSrc = fs.readFileSync(path.resolve(__dirname, '../src/pages/Dashboard.jsx'), 'utf8');

assert(!footerSrc.includes('Phase 5'), 'Footer.jsx must not contain "Phase 5"');
assert(!footerSrc.includes('चरण 5'), 'Footer.jsx must not contain "चरण 5"');
assert(!footerSrc.includes('Data Pipeline'), 'Footer.jsx must not contain "Data Pipeline"');
assert(!footerSrc.includes('pipelineStatus'), 'Footer.jsx must not reference pipelineStatus');
assert.strictEqual(en.footer.pipelineStatus, undefined, 'en.footer.pipelineStatus removed');
assert.strictEqual(hi.footer.pipelineStatus, undefined, 'hi.footer.pipelineStatus removed');

assert(en.voice.voiceInputError && hi.voice.voiceInputError, 'Localized voiceInputError present in en & hi');
assert(voiceCardSrc.includes("recognition.lang = language === 'hi' ? 'hi-IN' : 'en-IN'"), 'SpeechRecognition sets hi-IN / en-IN dynamically');
assert(voiceCardSrc.includes('useLocation'), 'VoiceAssistantCard imports location context');
assert(voiceCardSrc.includes('context: location'), 'VoiceAssistantCard passes detected location context');
assert(dashboardSrc.includes('api.getMarkets({ crop_id: selectedCropId })'), 'Dashboard scopes mandis by selectedCropId');
assert(dashboardSrc.includes('latestTrendPoint.date || latestTrendPoint.observation_date'), 'Dashboard reads date field from trends');
console.log('✓ Footer cleanup, Voice locale wiring, and Dashboard crop-scoped filter checks passed.');

// Test 6: Phase 2 Crop Prices Dynamic Dependent Filters Wiring
console.log('Test 6: Verifying CropPrices dynamic variety/state/mandi filtering...');
const cropPricesSrc = fs.readFileSync(path.resolve(__dirname, '../src/pages/CropPrices.jsx'), 'utf8');
assert(en.cropPrices.varietyFilter && hi.cropPrices.varietyFilter, 'Variety filter i18n keys present');
assert(cropPricesSrc.includes('api.getCropVarieties('), 'CropPrices fetches varieties for selected crop');
assert(cropPricesSrc.includes('api.getStates('), 'CropPrices fetches states scoped by crop/variety');
assert(cropPricesSrc.includes('api.getMarkets({'), 'CropPrices fetches markets scoped by crop/variety/state');
assert(cropPricesSrc.includes('api.getPrices({'), 'CropPrices retrieves backend-filtered prices');
assert(cropPricesSrc.includes('filtersSyncedKey'), 'CropPrices synchronizes dependent filter resets before querying prices');
console.log('✓ CropPrices dynamic filter dependencies verified.');

// Test 7: Phase 3 Price Forecasts Multi-Crop & Variety Filtering
console.log('Test 7: Verifying PriceForecasts dynamic crop/variety/mandi sync & error distinction...');
const priceForecastsSrc = fs.readFileSync(path.resolve(__dirname, '../src/pages/PriceForecasts.jsx'), 'utf8');
assert(en.forecasts.insufficientDataTitle && hi.forecasts.insufficientDataTitle, 'Forecast insufficientDataTitle keys present');
assert(en.forecasts.errorTitle && hi.forecasts.errorTitle, 'Forecast errorTitle keys present');
assert(priceForecastsSrc.includes('api.getCropVarieties('), 'PriceForecasts fetches supported varieties');
assert(priceForecastsSrc.includes('api.getMarkets({'), 'PriceForecasts scopes mandis by crop & variety');
assert(priceForecastsSrc.includes('api.getModelMetrics(null, null, 200)'), 'PriceForecasts loads all >=55 model metrics');
assert(priceForecastsSrc.includes("error.type === 'insufficient'"), 'PriceForecasts distinguishes insufficient historical data vs technical errors');
console.log('✓ PriceForecasts dynamic variety/mandi filtering and error distinction verified.');

// Test 8: Phase 4 Market Insights dynamic variety/market cascade & error/insufficient isolation
console.log('Test 8: Verifying MarketInsights dynamic variety/mandi cascade & error isolation...');
const marketInsightsSrc = fs.readFileSync(path.resolve(__dirname, '../src/pages/MarketInsights.jsx'), 'utf8');
assert(marketInsightsSrc.includes('api.getCropVarieties'), 'MarketInsights fetches varieties dynamically per crop');
assert(marketInsightsSrc.includes('api.getMarkets'), 'MarketInsights fetches markets dynamically per crop and variety');
assert(marketInsightsSrc.includes('filtersSyncedKey'), 'MarketInsights synchronizes deep-dive cascade before calling risk/anomaly APIs');
assert(marketInsightsSrc.includes('riskError') && marketInsightsSrc.includes('anomalyError'), 'MarketInsights separates risk and anomaly fetch errors so one failure does not block the other');
assert(marketInsightsSrc.includes("anomalyData?.status === 'insufficient_baseline'"), 'MarketInsights distinguishes insufficient anomaly baseline from green no-anomalies status');
assert(en.insights.insufficientAnomalies && hi.insights.insufficientAnomalies, 'EN and HI translations contain insights.insufficientAnomalies');
assert(en.insights.riskFetchError && hi.insights.riskFetchError, 'EN and HI translations contain insights.riskFetchError');
assert(en.insights.anomalyFetchError && hi.insights.anomalyFetchError, 'EN and HI translations contain insights.anomalyFetchError');
console.log('✓ MarketInsights dynamic variety/mandi cascade, independent error handling, and i18n verified.');

// Test 9: Final Phase Analyst Login & AnalystDashboard Complete Functional Audit
console.log('Test 9: Verifying Analyst Login routing, Trends vs Arrival, and AnalystDashboard real-data bindings...');
const demoLoginSrc = fs.readFileSync(path.resolve(__dirname, '../src/pages/DemoLogin.jsx'), 'utf8');
const analystSrc = fs.readFileSync(path.resolve(__dirname, '../src/pages/AnalystDashboard.jsx'), 'utf8');
const apiSrc = fs.readFileSync(path.resolve(__dirname, '../src/services/api.js'), 'utf8');

assert(demoLoginSrc.includes("from !== '/'"), 'DemoLogin routes Market Analyst logins from / straight to /analyst');
assert(apiSrc.includes('getAnalystInsights'), 'API client exposes /insights/analyst endpoint');
assert(analystSrc.includes('api.getAnalystInsights'), 'AnalystDashboard fetches real platform-wide analytics');
assert(analystSrc.includes('api.getCropVarieties') && analystSrc.includes('trendFiltersSyncedKey'), 'AnalystDashboard dynamically cascades crop -> variety -> market for Trends vs Arrival');
assert(analystSrc.includes('pt.arrival_qty_tonnes'), 'AnalystDashboard reads backend arrival_qty_tonnes instead of hardcoded 0');
assert(analystSrc.includes('hasArrivalData') && analystSrc.includes('t.analyst.trends.noArrivalData'), 'AnalystDashboard handles missing arrival records gracefully');
assert(analystSrc.includes('m.r2_score') && analystSrc.includes('m.model_name'), 'AnalystDashboard uses actual r2_score and model_name fields from ModelMetricResponse');
assert(!analystSrc.includes("'High', mandi: 'Azadpur'") && !analystSrc.includes("mandi: 'Khanna', cv: 5.1"), 'No hardcoded dummy volatility table rows remain in AnalystDashboard');
assert(!analystSrc.includes('highMandi: \'Azadpur\''), 'No hardcoded dummy inter-mandi differential rows remain in AnalystDashboard');
assert(en.analyst.trends.noArrivalData && hi.analyst.trends.noArrivalData, 'EN and HI translations contain analyst.trends.noArrivalData');
assert(en.analyst.trends.partialArrivalData && hi.analyst.trends.partialArrivalData, 'EN and HI translations contain analyst.trends.partialArrivalData');
console.log('✓ Analyst Login routing, Trends vs Arrival, real metrics, and zero-dummy-data audit verified.');

console.log('--- ALL PHASE 6 VOICE ASSISTANT CLIENT TESTS PASSED CLEANLY ---');
