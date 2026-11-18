import { en } from './en.js';
import { hi } from './hi.js';
import {
  getCropDisplayName,
  getCategoryDisplayName,
  CROP_TRANSLATIONS,
  CATEGORY_TRANSLATIONS,
  RISK_LEVEL_TRANSLATIONS,
  TREND_DIRECTION_TRANSLATIONS,
  ANOMALY_TYPE_TRANSLATIONS,
} from './crops.js';

export const translations = {
  en,
  hi,
};

/**
 * Resolves a dot-notation key (e.g. 'dashboard.stats.trackedMandis') with parameter interpolation.
 * Falls back to English if the key is missing in Hindi.
 */
export function translate(key, params = {}, lang = 'en') {
  if (!key) return '';

  const activeDict = translations[lang] || translations.en;
  const fallbackDict = translations.en;

  const getNestedValue = (obj, path) => {
    return path.split('.').reduce((acc, part) => (acc && acc[part] !== undefined ? acc[part] : undefined), obj);
  };

  let value = getNestedValue(activeDict, key);
  if (value === undefined) {
    value = getNestedValue(fallbackDict, key);
  }

  // If still not found, return the key itself
  if (value === undefined) {
    return key;
  }

  // If string, interpolate parameters like {count} or {{count}}
  if (typeof value === 'string' && params && typeof params === 'object') {
    return Object.keys(params).reduce((str, paramKey) => {
      const regex = new RegExp(`\\{\\{?\\s*${paramKey}\\s*\\}\\}?`, 'g');
      return str.replace(regex, params[paramKey]);
    }, value);
  }

  return value;
}

export {
  en,
  hi,
  getCropDisplayName,
  getCategoryDisplayName,
  CROP_TRANSLATIONS,
  CATEGORY_TRANSLATIONS,
  RISK_LEVEL_TRANSLATIONS,
  TREND_DIRECTION_TRANSLATIONS,
  ANOMALY_TYPE_TRANSLATIONS,
};
