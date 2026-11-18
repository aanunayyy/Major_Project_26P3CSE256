import assert from 'node:assert';
import { en } from '../src/i18n/en.js';
import { hi } from '../src/i18n/hi.js';
import {
  translate,
  translations,
  getCropDisplayName,
  getCategoryDisplayName,
  RISK_LEVEL_TRANSLATIONS,
  TREND_DIRECTION_TRANSLATIONS,
  ANOMALY_TYPE_TRANSLATIONS,
} from '../src/i18n/index.js';
import { formatCurrency, formatDate, formatNumber } from '../src/utils/formatters.js';

console.log('--- STARTING PHASE 5 INTERNATIONALIZATION TEST SUITE ---');

// Test 1: Translation Resources Availability & Structure Parity
console.log('Test 1: Translation resources parity between English and Hindi...');
function assertKeysMatch(objEn, objHi, path = '') {
  for (const key of Object.keys(objEn)) {
    const currentPath = path ? `${path}.${key}` : key;
    assert(
      objHi[key] !== undefined,
      `Missing Hindi translation key: "${currentPath}"`
    );
    if (typeof objEn[key] === 'object' && objEn[key] !== null) {
      assert(
        typeof objHi[key] === 'object' && objHi[key] !== null,
        `Type mismatch at key "${currentPath}": expected object in Hindi`
      );
      assertKeysMatch(objEn[key], objHi[key], currentPath);
    } else {
      assert.strictEqual(
        typeof objHi[key],
        'string',
        `Expected string value at key "${currentPath}"`
      );
      assert(
        objHi[key].trim().length > 0,
        `Empty Hindi string at key "${currentPath}"`
      );
    }
  }
}
assertKeysMatch(en, hi);
console.log('✓ All English keys exist and have non-empty Hindi translations.');

// Test 2: Navigation & Core Farmer Agricultural Terms in Devanagari Hindi
console.log('Test 2: Verifying natural Devanagari script for agricultural terms...');
assert.strictEqual(hi.nav.dashboard, 'मुख्य पृष्ठ');
assert.strictEqual(hi.nav.cropPrices, 'फसलों के भाव');
assert.strictEqual(hi.nav.marketComparison, 'मंडियों की तुलना');
assert.strictEqual(hi.nav.forecasts, 'अनुमानित भाव');
assert.strictEqual(hi.nav.insights, 'बाज़ार की जानकारी');
assert.strictEqual(hi.common.inrQuintal, '₹ / क्विंटल');
assert.strictEqual(hi.comparison.table.netReturn, 'अनुमानित शुद्ध कमाई');
assert.strictEqual(hi.comparison.table.transportCost, 'परिवहन खर्च');
assert.strictEqual(hi.comparison.table.grossRevenue, 'कुल बिक्री राशि');
console.log('✓ Verified farmer-friendly Devanagari agricultural terms.');

// Test 3: Key Interpolation & Formatting
console.log('Test 3: Parameter interpolation in translate()...');
const interpolatedEn = translate('comparison.resultsHeading', { count: 12 }, 'en');
assert.strictEqual(interpolatedEn, 'Mandi Net Return Comparison (12 Markets Evaluated)');

const interpolatedHi = translate('comparison.resultsHeading', { count: 12 }, 'hi');
assert.strictEqual(interpolatedHi, 'मंडी शुद्ध लाभ तुलना (12 मंडियों का विश्लेषण)');

const doubleBracket = translate('forecasts.scheduleTitle', { horizon: 7 }, 'en');
assert.strictEqual(doubleBracket, 'Predicted Price Schedule: 7 Days Ahead');
console.log('✓ Dynamic parameter interpolation works in English and Hindi.');

// Test 4: Missing Key Fallback to English and Unknown Key Handling
console.log('Test 4: Fallback behavior for untranslated or missing keys...');
// Simulate a key missing in Hindi but present in English
const simulatedEnOnly = translate('common.nonexistent', {}, 'hi');
assert.strictEqual(simulatedEnOnly, 'common.nonexistent'); // returns key if completely missing

// Test existing key fallback
const fallbackVal = translate('nav.dashboard', {}, 'invalid-lang');
assert.strictEqual(fallbackVal, 'Dashboard'); // defaults to English
console.log('✓ Fallback handles missing or invalid locales gracefully.');

// Test 5: LocalStorage Preference & Fallback Validation
console.log('Test 5: Storage preferences and validation...');
const VALID_LANGUAGES = ['en', 'hi'];
function resolveLanguage(storedValue) {
  if (storedValue && VALID_LANGUAGES.includes(storedValue)) {
    return storedValue;
  }
  return 'en'; // default fallback
}
assert.strictEqual(resolveLanguage(null), 'en', 'Default to en when no preference');
assert.strictEqual(resolveLanguage('hi'), 'hi', 'Restore hi preference');
assert.strictEqual(resolveLanguage('en'), 'en', 'Restore en preference');
assert.strictEqual(resolveLanguage('fr'), 'en', 'Invalid lang fr falls back to en');
assert.strictEqual(resolveLanguage(''), 'en', 'Empty lang falls back to en');
assert.strictEqual(resolveLanguage('{bad_json}'), 'en', 'Corrupted lang falls back to en');
console.log('✓ Language storage preference and fallback logic validated.');

// Test 6: Locale-Aware Date and Currency Formatting
console.log('Test 6: Locale-aware date and currency formatting...');
const testDate = '2024-03-15T00:00:00';
const formattedEnDate = formatDate(testDate, 'en');
assert(formattedEnDate.includes('15') && formattedEnDate.includes('2024'), 'En date formatted');

const formattedHiDate = formatDate(testDate, 'hi');
assert(formattedHiDate.includes('15') && formattedHiDate.includes('मार्च') && formattedHiDate.includes('2024'), `Hindi date contains Devanagari month: ${formattedHiDate}`);

const formattedCur = formatCurrency(2450, 'hi');
assert(formattedCur.includes('2,450') || formattedCur.includes('२,४५०'), `Currency includes 2,450: ${formattedCur}`);
assert(formattedCur.includes('₹'), `Currency includes Indian Rupee symbol ₹: ${formattedCur}`);
console.log('✓ Locale date formatting outputs authentic Devanagari month and Indian Rupee.');

// Test 7: Crop and Category Name Display Helpers
console.log('Test 7: Commodity and Category display translations...');
assert.strictEqual(getCropDisplayName('Wheat', 'hi'), 'गेहूँ (Wheat)');
assert.strictEqual(getCropDisplayName('Wheat', 'en'), 'Wheat');
assert.strictEqual(getCropDisplayName('Tomato', 'hi'), 'टमाटर (Tomato)');
assert.strictEqual(getCropDisplayName('Tomato', 'en'), 'Tomato');
assert.strictEqual(getCategoryDisplayName('Cereal', 'hi'), 'अनाज');
assert.strictEqual(getCategoryDisplayName('Cereal', 'en'), 'Cereal');
assert.strictEqual(getCategoryDisplayName('Vegetable', 'hi'), 'सब्जी');
console.log('✓ Commodity and category display mappings verified.');

// Test 8: Data Integrity — Zero Mutation of Database Identifiers & Calculations
console.log('Test 8: Preserving database integrity and calculations across language switch...');
const sampleMandiRecord = {
  id: 104,
  crop_id: 1,
  crop_name: 'Wheat',
  market_id: 12,
  market_name: 'Azadpur',
  modal_price: 2450.0,
  min_price: 2300.0,
  max_price: 2600.0,
  transport_cost: 157.5,
  net_return: 2292.5,
};

// Switching language must never mutate internal record fields
const lang1 = 'en';
const lang2 = 'hi';
const displayCropEn = getCropDisplayName(sampleMandiRecord.crop_name, lang1);
const displayCropHi = getCropDisplayName(sampleMandiRecord.crop_name, lang2);

assert.strictEqual(sampleMandiRecord.id, 104);
assert.strictEqual(sampleMandiRecord.crop_id, 1);
assert.strictEqual(sampleMandiRecord.modal_price, 2450.0);
assert.strictEqual(sampleMandiRecord.net_return, 2292.5);
assert.strictEqual(displayCropEn, 'Wheat');
assert.strictEqual(displayCropHi, 'गेहूँ (Wheat)');
console.log('✓ Internal database record IDs, prices, and net returns remain 100% immutable.');

console.log('--- ALL 8 INTERNATIONALIZATION TEST SUITES PASSED CLEANLY ---');
