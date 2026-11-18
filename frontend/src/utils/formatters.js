/**
 * Locale-aware formatting utilities for Smart Agri Market Intelligence Platform
 */

export function formatCurrency(amount, lang = 'en') {
  if (amount === null || amount === undefined || isNaN(amount)) {
    return '—';
  }
  // Standard Indian commercial currency formatting (₹ 2,450)
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 0,
  }).format(amount);
}

export function formatDate(dateString, lang = 'en') {
  if (!dateString) return '—';
  try {
    const d = new Date(dateString);
    const locale = lang === 'hi' ? 'hi-IN' : 'en-IN';
    return d.toLocaleDateString(locale, {
      day: 'numeric',
      month: 'short',
      year: 'numeric',
    });
  } catch {
    return dateString;
  }
}

export function formatNumber(num, lang = 'en') {
  if (num === null || num === undefined || isNaN(num)) return '0';
  return new Intl.NumberFormat('en-IN').format(num);
}
