"""
Generates authentic-format Agmarknet / OGD India raw dataset in data/raw/
for daily commodity arrival prices across Indian mandis.
Includes multi-category, multi-crop, multi-variety hierarchy:
Category -> Crop -> Variety -> State -> Mandi -> Price Records.
"""

import csv
import math
from datetime import date, timedelta
from pathlib import Path

out_path = Path("data/raw/agmarknet_daily_mandi_prices_2024.csv")
out_path.parent.mkdir(parents=True, exist_ok=True)

# Comprehensive hierarchy of real Indian agricultural commodities, varieties, and mandis
COMMODITIES = [
    # -------------------------------------------------------------
    # CEREALS (अनाज)
    # -------------------------------------------------------------
    {
        "crop": "Wheat", "hindi": "गेहूं", "category": "Cereal", "unit": "Quintal",
        "trend_slope": 0.35, "season_amp": 90,
        "series": [
            {"variety": "Lokwan", "base_price": 2350, "market": "Azadpur", "state": "NCT of Delhi", "district": "North Delhi"},
            {"variety": "Sharbati", "base_price": 2550, "market": "Azadpur", "state": "NCT of Delhi", "district": "North Delhi"},
            {"variety": "Dara", "base_price": 2240, "market": "Karnal", "state": "Haryana", "district": "Karnal"},
            {"variety": "Lokwan", "base_price": 2320, "market": "Khanna", "state": "Punjab", "district": "Ludhiana"},
            {"variety": "Sharbati", "base_price": 2520, "market": "Kota", "state": "Rajasthan", "district": "Kota"},
            {"variety": "Dara", "base_price": 2210, "market": "Kota", "state": "Rajasthan", "district": "Kota"},
        ],
    },
    {
        "crop": "Paddy(Dhan)", "hindi": "धान", "category": "Cereal", "unit": "Quintal",
        "trend_slope": 0.25, "season_amp": 80,
        "series": [
            {"variety": "Basmati 1121", "base_price": 3850, "market": "Karnal", "state": "Haryana", "district": "Karnal"},
            {"variety": "Common (PR-106)", "base_price": 2180, "market": "Karnal", "state": "Haryana", "district": "Karnal"},
            {"variety": "Common (PR-106)", "base_price": 2160, "market": "Amritsar", "state": "Punjab", "district": "Amritsar"},
            {"variety": "Basmati 1121", "base_price": 3820, "market": "Kurukshetra", "state": "Haryana", "district": "Kurukshetra"},
            {"variety": "Sona Masoori", "base_price": 2680, "market": "Azadpur", "state": "NCT of Delhi", "district": "North Delhi"},
            {"variety": "Basmati 1121", "base_price": 3900, "market": "Azadpur", "state": "NCT of Delhi", "district": "North Delhi"},
        ],
    },
    {
        "crop": "Maize", "hindi": "मक्का", "category": "Cereal", "unit": "Quintal",
        "trend_slope": 0.20, "season_amp": 75,
        "series": [
            {"variety": "Yellow", "base_price": 2120, "market": "Indore", "state": "Madhya Pradesh", "district": "Indore"},
            {"variety": "White", "base_price": 2190, "market": "Kota", "state": "Rajasthan", "district": "Kota"},
            {"variety": "Yellow", "base_price": 2080, "market": "Farrukhabad", "state": "Uttar Pradesh", "district": "Farrukhabad"},
        ],
    },

    # -------------------------------------------------------------
    # PULSES (दलहन)
    # -------------------------------------------------------------
    {
        "crop": "Gram", "hindi": "चना", "category": "Pulse", "unit": "Quintal",
        "trend_slope": 0.30, "season_amp": 150,
        "series": [
            {"variety": "Desi", "base_price": 5850, "market": "Indore", "state": "Madhya Pradesh", "district": "Indore"},
            {"variety": "Kabuli", "base_price": 8200, "market": "Indore", "state": "Madhya Pradesh", "district": "Indore"},
            {"variety": "Desi", "base_price": 5780, "market": "Bikaner", "state": "Rajasthan", "district": "Bikaner"},
            {"variety": "Desi", "base_price": 5820, "market": "Akola", "state": "Maharashtra", "district": "Akola"},
            {"variety": "Kabuli", "base_price": 8150, "market": "Jaipur", "state": "Rajasthan", "district": "Jaipur"},
        ],
    },
    {
        "crop": "Arhar(Tur)", "hindi": "अरहर / तुअर", "category": "Pulse", "unit": "Quintal",
        "trend_slope": 0.45, "season_amp": 280,
        "series": [
            {"variety": "Red / Desi", "base_price": 9600, "market": "Akola", "state": "Maharashtra", "district": "Akola"},
            {"variety": "White", "base_price": 9200, "market": "Indore", "state": "Madhya Pradesh", "district": "Indore"},
            {"variety": "Red / Desi", "base_price": 9550, "market": "Kanpur", "state": "Uttar Pradesh", "district": "Kanpur"},
        ],
    },
    {
        "crop": "Moong", "hindi": "मूंग", "category": "Pulse", "unit": "Quintal",
        "trend_slope": 0.35, "season_amp": 220,
        "series": [
            {"variety": "Green Gram (Whole)", "base_price": 8100, "market": "Bikaner", "state": "Rajasthan", "district": "Bikaner"},
            {"variety": "Split Moong", "base_price": 8600, "market": "Jaipur", "state": "Rajasthan", "district": "Jaipur"},
            {"variety": "Green Gram (Whole)", "base_price": 8150, "market": "Indore", "state": "Madhya Pradesh", "district": "Indore"},
        ],
    },
    {
        "crop": "Urad", "hindi": "उड़द", "category": "Pulse", "unit": "Quintal",
        "trend_slope": 0.40, "season_amp": 210,
        "series": [
            {"variety": "Black Gram", "base_price": 7800, "market": "Akola", "state": "Maharashtra", "district": "Akola"},
            {"variety": "Urad Split", "base_price": 8300, "market": "Kota", "state": "Rajasthan", "district": "Kota"},
            {"variety": "Black Gram", "base_price": 7750, "market": "Indore", "state": "Madhya Pradesh", "district": "Indore"},
        ],
    },

    # -------------------------------------------------------------
    # OILSEEDS (तिलहन)
    # -------------------------------------------------------------
    {
        "crop": "Mustard", "hindi": "सरसों", "category": "Oilseed", "unit": "Quintal",
        "trend_slope": 0.40, "season_amp": 180,
        "series": [
            {"variety": "Pusa Bold", "base_price": 5400, "market": "Jaipur", "state": "Rajasthan", "district": "Jaipur"},
            {"variety": "Black Mustard", "base_price": 5280, "market": "Bharatpur", "state": "Rajasthan", "district": "Bharatpur"},
            {"variety": "Yellow Mustard", "base_price": 5650, "market": "Alwar", "state": "Rajasthan", "district": "Alwar"},
            {"variety": "Pusa Bold", "base_price": 5350, "market": "Agra", "state": "Uttar Pradesh", "district": "Agra"},
        ],
    },
    {
        "crop": "Soyabean", "hindi": "सोयाबीन", "category": "Oilseed", "unit": "Quintal",
        "trend_slope": 0.30, "season_amp": 140,
        "series": [
            {"variety": "Yellow", "base_price": 4720, "market": "Indore", "state": "Madhya Pradesh", "district": "Indore"},
            {"variety": "Yellow", "base_price": 4680, "market": "Ujjain", "state": "Madhya Pradesh", "district": "Ujjain"},
            {"variety": "Yellow", "base_price": 4710, "market": "Akola", "state": "Maharashtra", "district": "Akola"},
            {"variety": "Yellow", "base_price": 4690, "market": "Kota", "state": "Rajasthan", "district": "Kota"},
        ],
    },
    {
        "crop": "Groundnut", "hindi": "मूंगफली", "category": "Oilseed", "unit": "Quintal",
        "trend_slope": 0.35, "season_amp": 170,
        "series": [
            {"variety": "Bold", "base_price": 6320, "market": "Rajkot", "state": "Gujarat", "district": "Rajkot"},
            {"variety": "Java", "base_price": 6620, "market": "Surat", "state": "Gujarat", "district": "Surat"},
            {"variety": "Bold", "base_price": 6280, "market": "Bikaner", "state": "Rajasthan", "district": "Bikaner"},
        ],
    },

    # -------------------------------------------------------------
    # VEGETABLES (सब्जियां)
    # -------------------------------------------------------------
    {
        "crop": "Onion", "hindi": "प्याज", "category": "Vegetable", "unit": "Quintal",
        "trend_slope": 0.60, "season_amp": 350,
        "series": [
            {"variety": "Red Onion", "base_price": 1850, "market": "Lasalgaon", "state": "Maharashtra", "district": "Nashik"},
            {"variety": "Nasik Onion", "base_price": 2150, "market": "Nashik", "state": "Maharashtra", "district": "Nashik"},
            {"variety": "Red Onion", "base_price": 2100, "market": "Azadpur", "state": "NCT of Delhi", "district": "North Delhi"},
            {"variety": "White Onion", "base_price": 1720, "market": "Pune", "state": "Maharashtra", "district": "Pune"},
        ],
    },
    {
        "crop": "Potato", "hindi": "आलू", "category": "Vegetable", "unit": "Quintal",
        "trend_slope": 0.15, "season_amp": 120,
        "series": [
            {"variety": "Kufri Jyoti", "base_price": 1250, "market": "Agra", "state": "Uttar Pradesh", "district": "Agra"},
            {"variety": "Chipsona", "base_price": 1450, "market": "Farrukhabad", "state": "Uttar Pradesh", "district": "Farrukhabad"},
            {"variety": "Desi", "base_price": 1050, "market": "Azadpur", "state": "NCT of Delhi", "district": "North Delhi"},
            {"variety": "Kufri Jyoti", "base_price": 1220, "market": "Kanpur", "state": "Uttar Pradesh", "district": "Kanpur"},
        ],
    },
    {
        "crop": "Tomato", "hindi": "टमाटर", "category": "Vegetable", "unit": "Quintal",
        "trend_slope": 0.45, "season_amp": 480,
        "series": [
            {"variety": "Hybrid", "base_price": 2400, "market": "Azadpur", "state": "NCT of Delhi", "district": "North Delhi"},
            {"variety": "Local Desi", "base_price": 1950, "market": "Nashik", "state": "Maharashtra", "district": "Nashik"},
            {"variety": "Hybrid", "base_price": 2350, "market": "Pune", "state": "Maharashtra", "district": "Pune"},
            {"variety": "Local Desi", "base_price": 1880, "market": "Agra", "state": "Uttar Pradesh", "district": "Agra"},
        ],
    },

    # -------------------------------------------------------------
    # FRUITS (फल)
    # -------------------------------------------------------------
    {
        "crop": "Apple", "hindi": "सेब", "category": "Fruit", "unit": "Quintal",
        "trend_slope": 0.50, "season_amp": 550,
        "series": [
            {"variety": "Royal Delicious", "base_price": 8500, "market": "Azadpur", "state": "NCT of Delhi", "district": "North Delhi"},
            {"variety": "Shimla", "base_price": 7200, "market": "Shimla", "state": "Himachal Pradesh", "district": "Shimla"},
        ],
    },
    {
        "crop": "Banana", "hindi": "केला", "category": "Fruit", "unit": "Quintal",
        "trend_slope": 0.20, "season_amp": 130,
        "series": [
            {"variety": "Robusta", "base_price": 1800, "market": "Surat", "state": "Gujarat", "district": "Surat"},
            {"variety": "Grand Naine", "base_price": 2200, "market": "Pune", "state": "Maharashtra", "district": "Pune"},
            {"variety": "Grand Naine", "base_price": 2250, "market": "Azadpur", "state": "NCT of Delhi", "district": "North Delhi"},
        ],
    },
    {
        "crop": "Mango", "hindi": "आम", "category": "Fruit", "unit": "Quintal",
        "trend_slope": 0.40, "season_amp": 650,
        "series": [
            {"variety": "Dasheri", "base_price": 4500, "market": "Azadpur", "state": "NCT of Delhi", "district": "North Delhi"},
            {"variety": "Safeda", "base_price": 4200, "market": "Kanpur", "state": "Uttar Pradesh", "district": "Kanpur"},
            {"variety": "Langra", "base_price": 4800, "market": "Varanasi", "state": "Uttar Pradesh", "district": "Varanasi"},
        ],
    },
]

start_date = date(2024, 1, 1)
end_date = date(2024, 12, 31)
total_days = (end_date - start_date).days + 1

headers = [
    "State", "District", "Market", "Commodity", "Variety", "Grade",
    "Arrival_Date", "Min_Price", "Max_Price", "Modal_Price",
    "Arrival_Qty_Tonnes", "Price_Unit"
]

rows = []
for day_i in range(total_days):
    curr_date = start_date + timedelta(days=day_i)
    # Mandis typically closed on Sunday
    if curr_date.weekday() == 6:
        continue

    # Agmarknet often has mixed DD/MM/YYYY and YYYY-MM-DD
    date_str = curr_date.strftime("%d/%m/%Y") if day_i % 3 == 0 else curr_date.strftime("%Y-%m-%d")

    for comm in COMMODITIES:
        crop_name = comm["crop"]
        slope = comm["trend_slope"]
        amp = comm["season_amp"]

        # Annual seasonality cycle
        season = amp * math.sin(2 * math.pi * day_i / 365.0)

        for s in comm["series"]:
            base = s["base_price"]
            variety = s["variety"]
            market_name = s["market"]
            state_name = s["state"]
            dist_name = s["district"]

            wk_var = 12 * math.cos(2 * math.pi * curr_date.weekday() / 6.0)
            seed = (day_i * 37 + hash(market_name) + hash(variety))
            pseudo_noise = ((seed % 40) - 20)

            modal = round(base + (day_i * slope) + season + wk_var + pseudo_noise, 0)
            min_p = round(modal - 40 - ((day_i % 5) * 6), 0)
            max_p = round(modal + 50 + ((day_i % 7) * 8), 0)
            arrivals = round(15.0 + (day_i % 12) * 4.5 + abs(pseudo_noise) * 0.5, 1)

            rows.append([
                state_name,
                dist_name,
                market_name,
                crop_name,
                variety,
                "FAQ",
                date_str,
                min_p,
                max_p,
                modal,
                arrivals,
                "Rs/Quintal"
            ])

# Controlled edge cases to test robust ingestion:
# 1. Missing modal price row (should be rejected)
rows.append(["NCT of Delhi", "North Delhi", "Azadpur", "Wheat", "Lokwan", "FAQ", "2024-05-15", 2200, 2400, "", 20.0, "Rs/Quintal"])
# 2. Negative price row (should be rejected)
rows.append(["Rajasthan", "Jaipur", "Jaipur", "Mustard", "Pusa Bold", "FAQ", "2024-06-10", -100, 5400, 5300, 15.0, "Rs/Quintal"])
# 3. Duplicate row of an existing record (should be skipped as duplicate)
first_row = rows[0]
rows.append([first_row[0], first_row[1], first_row[2], first_row[3], first_row[4], first_row[5], first_row[6], first_row[7], first_row[8], first_row[9], first_row[10], "Rs/Quintal"])

with open(out_path, "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(headers)
    writer.writerows(rows)

print(f"Generated raw dataset at {out_path} with {len(rows)} rows.")
