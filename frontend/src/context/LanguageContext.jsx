import React, { createContext, useContext, useState, useEffect, useMemo, useCallback } from 'react';
import {
  translations,
  translate,
  getCropDisplayName,
  getCategoryDisplayName,
  RISK_LEVEL_TRANSLATIONS,
  TREND_DIRECTION_TRANSLATIONS,
  ANOMALY_TYPE_TRANSLATIONS,
} from '../i18n';
import { formatCurrency as fc, formatDate as fd, formatNumber as fn } from '../utils/formatters';

export const LanguageContext = createContext();

const STORAGE_KEY = 'smart_agri_language';
const VALID_LANGUAGES = ['en', 'hi'];

export const LanguageProvider = ({ children }) => {
  const [language, setLanguageState] = useState(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY) || localStorage.getItem('agri_language');
      if (saved && VALID_LANGUAGES.includes(saved)) {
        return saved;
      }
    } catch (e) {
      console.warn('Could not read stored language preference:', e);
    }
    return 'en';
  });

  const setLanguage = useCallback((newLang) => {
    if (VALID_LANGUAGES.includes(newLang)) {
      setLanguageState(newLang);
      try {
        localStorage.setItem(STORAGE_KEY, newLang);
        localStorage.setItem('agri_language', newLang);
      } catch (e) {
        console.warn('Could not save language preference:', e);
      }
    }
  }, []);

  const toggleLanguage = useCallback(() => {
    setLanguage(language === 'en' ? 'hi' : 'en');
  }, [language, setLanguage]);

  // Create unified callable and property-accessible `t` object
  const t = useMemo(() => {
    const tFn = (key, params) => translate(key, params, language);

    return new Proxy(tFn, {
      get(target, prop) {
        if (prop in target) return target[prop];
        const active = translations[language] || translations.en;
        const fallback = translations.en;
        return active[prop] !== undefined ? active[prop] : fallback[prop];
      },
    });
  }, [language]);

  // Helpers bound to active language
  const getCropName = useCallback(
    (name) => getCropDisplayName(name, language),
    [language]
  );

  const getCategoryName = useCallback(
    (cat) => getCategoryDisplayName(cat, language),
    [language]
  );

  const formatCurrency = useCallback(
    (amount) => fc(amount, language),
    [language]
  );

  const formatDate = useCallback(
    (dateString) => fd(dateString, language),
    [language]
  );

  const formatNumber = useCallback(
    (num) => fn(num, language),
    [language]
  );

  const value = useMemo(
    () => ({
      language,
      setLanguage,
      toggleLanguage,
      t,
      getCropName,
      getCategoryName,
      formatCurrency,
      formatDate,
      formatNumber,
      translations,
      RISK_LEVEL_TRANSLATIONS,
      TREND_DIRECTION_TRANSLATIONS,
      ANOMALY_TYPE_TRANSLATIONS,
    }),
    [
      language,
      setLanguage,
      toggleLanguage,
      t,
      getCropName,
      getCategoryName,
      formatCurrency,
      formatDate,
      formatNumber,
    ]
  );

  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>;
};

export const useLanguage = () => {
  const context = useContext(LanguageContext);
  if (!context) {
    throw new Error('useLanguage must be used within a LanguageProvider');
  }
  return context;
};
