// Bilingual display helpers for agricultural commodities, categories, and units

export const CROP_TRANSLATIONS = {
  Wheat: { hi: 'गेहूँ', en: 'Wheat' },
  Rice: { hi: 'धान / चावल', en: 'Rice / Paddy' },
  Paddy: { hi: 'धान', en: 'Paddy' },
  Tomato: { hi: 'टमाटर', en: 'Tomato' },
  Potato: { hi: 'आलू', en: 'Potato' },
  Onion: { hi: 'प्याज', en: 'Onion' },
  Mustard: { hi: 'सरसों', en: 'Mustard' },
  Soybean: { hi: 'सोयाबीन', en: 'Soybean' },
  Cotton: { hi: 'कपास', en: 'Cotton' },
  Maize: { hi: 'मक्का', en: 'Maize' },
  Gram: { hi: 'चना', en: 'Gram' },
  Chana: { hi: 'चना', en: 'Chana' },
  Barley: { hi: 'जौ', en: 'Barley' },
  Bajra: { hi: 'बाजरा', en: 'Bajra' },
  Jowar: { hi: 'ज्वार', en: 'Jowar' },
  Garlic: { hi: 'लहसुन', en: 'Garlic' },
  Ginger: { hi: 'अदरक', en: 'Ginger' },
  Turmeric: { hi: 'हल्दी', en: 'Turmeric' },
  Chilli: { hi: 'मिर्च', en: 'Chilli' },
  GreenChilli: { hi: 'हरी मिर्च', en: 'Green Chilli' },
};

export const CATEGORY_TRANSLATIONS = {
  All: { hi: 'सभी फसलें', en: 'All' },
  Cereal: { hi: 'अनाज', en: 'Cereal' },
  Pulse: { hi: 'दलहन', en: 'Pulse' },
  Vegetable: { hi: 'सब्जी', en: 'Vegetable' },
  Oilseed: { hi: 'तिलहन', en: 'Oilseed' },
  Spice: { hi: 'मसाला', en: 'Spice' },
  Fruit: { hi: 'फल', en: 'Fruit' },
  Fiber: { hi: 'रेशा', en: 'Fiber' },
};

export const RISK_LEVEL_TRANSLATIONS = {
  LOW: { hi: 'कम जोखिम', en: 'LOW RISK' },
  MODERATE: { hi: 'मध्यम जोखिम', en: 'MODERATE RISK' },
  HIGH: { hi: 'अधिक जोखिम', en: 'HIGH RISK' },
};

export const TREND_DIRECTION_TRANSLATIONS = {
  UPWARD: { hi: 'बढ़त (तेजी)', en: 'UPWARD' },
  DOWNWARD: { hi: 'गिरावट (मंदी)', en: 'DOWNWARD' },
  STABLE: { hi: 'स्थिर', en: 'STABLE' },
};

export const ANOMALY_TYPE_TRANSLATIONS = {
  SPIKE: { hi: 'अचानक उछाल (तेजी)', en: 'PRICE SPIKE' },
  DROP: { hi: 'अचानक गिरावट (मंदी)', en: 'PRICE DROP' },
};

export function getCropDisplayName(name, lang = 'en') {
  if (!name) return '';
  // If the commodity name from DB has composite format "English (Hindi)" like "Wheat (गेहूं)"
  const compositeMatch = name.match(/^([^(]+)\(([^)]+)\)$/);
  if (compositeMatch) {
    const enPart = compositeMatch[1].trim();
    const hiPart = compositeMatch[2].trim();
    return lang === 'hi' ? hiPart : enPart;
  }
  const match = CROP_TRANSLATIONS[name];
  if (match) {
    return lang === 'hi' ? `${match.hi} (${name})` : name;
  }
  return name;
}

export function getCategoryDisplayName(category, lang = 'en') {
  if (!category) return '';
  const match = CATEGORY_TRANSLATIONS[category];
  if (match) {
    return lang === 'hi' ? match.hi : match.en;
  }
  return category;
}
