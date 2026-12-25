"""Static catalog of 10 Indian retail stores and 60 realistic SKUs.

All sales and inventory numbers generated from this catalog are SYNTHETIC.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any


@dataclass(frozen=True)
class StoreSpec:
    store_id: str
    store_idx: int
    name: str
    city: str
    area: str
    region: str  # "south", "west", "north", "south_west"
    store_type: str  # "kirana" or "dark_store"
    lat: float
    lon: float
    demand_scale: float
    open_hour: int
    close_hour: int  # exclusive (24 means 24/7)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ItemSpec:
    item_id: str
    item_idx: int
    name: str
    category: str
    unit: str
    price_inr: float
    cost_inr: float
    base_hourly_demand: float
    perishability_days: int  # 1 = highly perishable, 365 = shelf-stable
    perishability_score: float  # 0..1 (1 = spoils fastest)
    stockout_cost_inr: float  # lost margin + customer churn penalty
    rain_elasticity: float  # >0 increases demand on rainy hours, <0 drops
    salary_day_lift: float  # multiplier lift on days 1-5 and 28-31
    weekend_lift: float  # multiplier lift on Sat/Sun
    promo_lift: float  # multiplier lift when on promotion
    hourly_profile: str  # "morning_peak", "evening_peak", "dual_peak", "all_day", "afternoon_peak"
    festival_sensitivity: float  # 0.7..1.3 item-specific tweak on top of category lift

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


CATEGORIES: list[str] = [
    "dairy",
    "sweets",
    "snacks",
    "beverages",
    "staples",
    "bakery",
    "fresh_produce",
    "instant_food",
    "puja",
    "household",
    "personal_care",
    "ice_cream",
]
CATEGORY_TO_IDX: dict[str, int] = {c: i for i, c in enumerate(CATEGORIES)}

STORES: list[StoreSpec] = [
    StoreSpec("STR01", 0, "Sri Lakshmi Kirana", "Bengaluru", "Indiranagar", "south", "kirana", 12.9784, 77.6408, 1.05, 6, 23),
    StoreSpec("STR02", 1, "QuickStock Dark - Koramangala", "Bengaluru", "Koramangala", "south", "dark_store", 12.9352, 77.6245, 1.45, 0, 24),
    StoreSpec("STR03", 2, "Annapurna Super Mart", "Hyderabad", "Madhapur", "south_west", "kirana", 17.4483, 78.3915, 1.15, 6, 23),
    StoreSpec("STR04", 3, "QuickStock Dark - Banjara", "Hyderabad", "Banjara Hills", "south_west", "dark_store", 17.4156, 78.4347, 1.38, 0, 24),
    StoreSpec("STR05", 4, "Patel Provision Store", "Mumbai", "Andheri West", "west", "kirana", 19.1364, 72.8296, 1.25, 6, 23),
    StoreSpec("STR06", 5, "QuickStock Dark - Bandra", "Mumbai", "Bandra West", "west", "dark_store", 19.0596, 72.8295, 1.55, 0, 24),
    StoreSpec("STR07", 6, "Sharma Daily Needs", "Delhi NCR", "Saket", "north", "kirana", 28.5245, 77.2066, 1.08, 7, 23),
    StoreSpec("STR08", 7, "QuickStock Dark - Gurgaon", "Delhi NCR", "DLF Phase 4", "north", "dark_store", 28.4675, 77.0812, 1.42, 0, 24),
    StoreSpec("STR09", 8, "Balaji Corner Store", "Chennai", "Adyar", "south", "kirana", 13.0012, 80.2565, 0.96, 6, 22),
    StoreSpec("STR10", 9, "Deshmukh Kirana Hub", "Pune", "Hinjewadi", "west", "kirana", 18.5912, 73.7389, 1.02, 6, 23),
]

# 60 realistic Indian kirana & dark-store SKUs (5 per category across 12 categories)
_RAW_ITEMS: list[tuple[str, str, str, float, float, float, int, float, float, float, float, str, float]] = [
    # (name, category, unit, price, cost, base_hr, perish_days, rain_el, sal_lift, wknd_lift, promo_lift, profile, fest_sens)
    # --- Dairy (5) ---
    ("Full Cream Milk 500ml", "dairy", "pouch", 34, 30, 5.2, 2, 0.08, 0.03, 1.12, 1.22, "morning_peak", 1.00),
    ("Toned Milk 1L", "dairy", "pack", 56, 50, 3.8, 2, 0.06, 0.04, 1.10, 1.20, "morning_peak", 1.00),
    ("Fresh Curd Cup 400g", "dairy", "cup", 38, 30, 2.7, 3, -0.05, 0.05, 1.18, 1.25, "dual_peak", 1.05),
    ("Paneer Block 200g", "dairy", "pack", 95, 74, 1.9, 4, 0.04, 0.14, 1.38, 1.28, "evening_peak", 1.15),
    ("Salted Butter 100g", "dairy", "pack", 60, 49, 1.7, 30, 0.05, 0.08, 1.18, 1.20, "morning_peak", 1.02),
    # --- Sweets (5) ---
    ("Kaju Katli Box 250g", "sweets", "box", 240, 175, 0.9, 10, -0.04, 0.18, 1.28, 1.35, "evening_peak", 1.20),
    ("Gulab Jamun Tin 500g", "sweets", "tin", 145, 108, 1.1, 90, 0.02, 0.15, 1.25, 1.32, "evening_peak", 1.15),
    ("Soan Papdi Box 250g", "sweets", "box", 110, 78, 1.3, 60, -0.02, 0.12, 1.20, 1.40, "evening_peak", 1.22),
    ("Motichoor Ladoo 400g", "sweets", "box", 160, 118, 1.0, 5, -0.03, 0.10, 1.26, 1.30, "evening_peak", 1.25),
    ("Rasgulla Tin 500g", "sweets", "tin", 135, 98, 0.95, 60, 0.00, 0.12, 1.22, 1.28, "evening_peak", 1.12),
    # --- Snacks (5) ---
    ("Masala Chips 90g", "snacks", "pack", 30, 21, 3.6, 120, 0.22, 0.06, 1.34, 1.42, "evening_peak", 1.08),
    ("Aloo Bhujia 200g", "snacks", "pack", 58, 41, 2.4, 150, 0.18, 0.08, 1.26, 1.38, "evening_peak", 1.12),
    ("Salted Peanuts 150g", "snacks", "pack", 45, 32, 1.8, 150, 0.20, 0.05, 1.28, 1.35, "evening_peak", 1.05),
    ("Cream Biscuits 120g", "snacks", "pack", 25, 18, 3.1, 180, 0.16, 0.04, 1.18, 1.30, "dual_peak", 0.98),
    ("Mixed Dry Fruits 250g", "snacks", "pack", 280, 205, 0.85, 180, 0.02, 0.20, 1.24, 1.36, "evening_peak", 1.28),
    # --- Beverages (5) ---
    ("Cola Bottle 750ml", "beverages", "bottle", 45, 33, 2.9, 180, -0.14, 0.08, 1.36, 1.40, "afternoon_peak", 1.12),
    ("Mango Juice 1L", "beverages", "carton", 110, 82, 1.5, 180, -0.08, 0.12, 1.26, 1.35, "afternoon_peak", 1.08),
    ("Assam Tea 250g", "beverages", "pack", 130, 98, 1.4, 365, 0.28, 0.10, 1.10, 1.26, "morning_peak", 0.96),
    ("Instant Coffee 50g", "beverages", "jar", 165, 126, 0.95, 365, 0.24, 0.14, 1.14, 1.28, "morning_peak", 0.95),
    ("Packaged Water 1L", "beverages", "bottle", 20, 13, 3.8, 365, -0.12, 0.04, 1.20, 1.20, "afternoon_peak", 1.05),
    # --- Staples (5) ---
    ("Whole Wheat Atta 5kg", "staples", "bag", 265, 225, 1.4, 120, 0.10, 0.26, 1.22, 1.28, "dual_peak", 1.02),
    ("Basmati Rice 1kg", "staples", "bag", 115, 92, 1.6, 365, 0.06, 0.22, 1.20, 1.25, "dual_peak", 1.08),
    ("Toor Dal 1kg", "staples", "pack", 165, 138, 1.3, 270, 0.08, 0.20, 1.16, 1.22, "dual_peak", 1.02),
    ("Sunflower Oil 1L", "staples", "pouch", 145, 122, 1.5, 270, 0.05, 0.22, 1.18, 1.24, "dual_peak", 1.10),
    ("Sugar Pack 1kg", "staples", "pack", 48, 41, 2.0, 365, 0.04, 0.12, 1.12, 1.18, "all_day", 1.14),
    # --- Bakery (5) ---
    ("White Bread 400g", "bakery", "loaf", 42, 32, 3.2, 3, 0.12, 0.03, 1.16, 1.18, "morning_peak", 0.95),
    ("Brown Bread 400g", "bakery", "loaf", 50, 38, 2.1, 3, 0.10, 0.05, 1.14, 1.18, "morning_peak", 0.94),
    ("Pav Buns 6pc", "bakery", "pack", 30, 22, 1.9, 2, 0.14, 0.04, 1.26, 1.20, "evening_peak", 0.96),
    ("Plum Cake Slice 200g", "bakery", "pack", 85, 60, 0.95, 14, 0.06, 0.10, 1.22, 1.30, "evening_peak", 1.18),
    ("Rusks Toast 300g", "bakery", "pack", 55, 40, 1.5, 60, 0.20, 0.06, 1.12, 1.24, "morning_peak", 0.92),
    # --- Fresh Produce (5) ---
    ("Tomatoes 1kg", "fresh_produce", "kg", 48, 34, 3.0, 3, 0.06, 0.05, 1.20, 1.22, "morning_peak", 0.95),
    ("Onions 1kg", "fresh_produce", "kg", 42, 31, 3.4, 14, 0.08, 0.06, 1.18, 1.18, "morning_peak", 0.96),
    ("Potatoes 1kg", "fresh_produce", "kg", 36, 26, 3.1, 21, 0.10, 0.05, 1.18, 1.16, "morning_peak", 0.94),
    ("Bananas 6pc", "fresh_produce", "bunch", 45, 32, 2.7, 3, -0.04, 0.04, 1.16, 1.20, "morning_peak", 1.08),
    ("Coriander Bunch", "fresh_produce", "bunch", 15, 9, 2.4, 2, 0.05, 0.02, 1.18, 1.15, "morning_peak", 0.95),
    # --- Instant Food (5) ---
    ("Masala Noodles 70g", "instant_food", "pack", 15, 11, 4.1, 240, 0.36, 0.04, 1.28, 1.36, "evening_peak", 0.92),
    ("Cup Noodles 70g", "instant_food", "cup", 50, 36, 1.7, 240, 0.30, 0.08, 1.24, 1.34, "evening_peak", 0.90),
    ("Ready Poha Mix 180g", "instant_food", "pack", 55, 40, 1.2, 180, 0.18, 0.08, 1.18, 1.28, "morning_peak", 0.90),
    ("Tomato Soup Pouch", "instant_food", "pouch", 20, 14, 1.5, 240, 0.38, 0.06, 1.16, 1.30, "evening_peak", 0.94),
    ("Oats Pack 500g", "instant_food", "pack", 99, 75, 1.1, 240, 0.08, 0.12, 1.10, 1.25, "morning_peak", 0.92),
    # --- Puja (5) ---
    ("Incense Sticks 100g", "puja", "box", 60, 38, 1.1, 365, 0.02, 0.06, 1.18, 1.22, "morning_peak", 1.18),
    ("Ghee Diya Pack 30pc", "puja", "box", 120, 78, 0.85, 180, 0.00, 0.10, 1.20, 1.30, "evening_peak", 1.35),
    ("Camphor Tablets 50g", "puja", "jar", 80, 52, 0.9, 365, 0.02, 0.06, 1.15, 1.20, "morning_peak", 1.20),
    ("Puja Oil 500ml", "puja", "bottle", 110, 78, 0.8, 365, 0.00, 0.10, 1.18, 1.24, "morning_peak", 1.22),
    ("Kumkum & Haldi Set", "puja", "pack", 40, 24, 0.75, 365, -0.02, 0.05, 1.14, 1.22, "morning_peak", 1.26),
    # --- Household (5) ---
    ("Dishwash Gel 500ml", "household", "bottle", 115, 84, 1.0, 365, 0.08, 0.18, 1.16, 1.28, "all_day", 1.08),
    ("Detergent Powder 1kg", "household", "pack", 135, 102, 1.1, 365, 0.10, 0.22, 1.18, 1.26, "all_day", 1.06),
    ("Floor Cleaner 1L", "household", "bottle", 185, 134, 0.8, 365, 0.14, 0.20, 1.20, 1.30, "all_day", 1.16),
    ("Garbage Bags 30pc", "household", "roll", 75, 49, 0.95, 365, 0.06, 0.12, 1.14, 1.25, "all_day", 1.05),
    ("Aluminum Foil 9m", "household", "roll", 95, 65, 0.8, 365, 0.04, 0.12, 1.16, 1.24, "evening_peak", 1.10),
    # --- Personal Care (5) ---
    ("Bath Soap 100g", "personal_care", "bar", 42, 30, 1.8, 365, 0.04, 0.14, 1.14, 1.26, "all_day", 1.02),
    ("Toothpaste 150g", "personal_care", "tube", 95, 70, 1.2, 365, 0.02, 0.14, 1.12, 1.24, "morning_peak", 0.96),
    ("Shampoo Sachet 16pc", "personal_care", "strip", 32, 22, 1.9, 365, 0.06, 0.08, 1.15, 1.25, "all_day", 1.00),
    ("Handwash Refill 750ml", "personal_care", "pouch", 110, 79, 0.85, 365, 0.10, 0.16, 1.14, 1.28, "all_day", 1.02),
    ("Pocket Tissues 10pc", "personal_care", "pack", 65, 44, 1.0, 365, 0.16, 0.06, 1.12, 1.22, "all_day", 1.00),
    # --- Ice Cream (5) ---
    ("Vanilla Tub 700ml", "ice_cream", "tub", 160, 110, 0.9, 180, -0.35, 0.14, 1.48, 1.42, "evening_peak", 1.05),
    ("Choco Cone 120ml", "ice_cream", "cone", 40, 26, 1.8, 180, -0.38, 0.08, 1.46, 1.40, "afternoon_peak", 1.02),
    ("Mango Dolly Bar", "ice_cream", "bar", 25, 16, 1.6, 180, -0.40, 0.06, 1.42, 1.38, "afternoon_peak", 1.00),
    ("Kulfi Malai Stick", "ice_cream", "stick", 35, 22, 1.3, 180, -0.30, 0.08, 1.40, 1.36, "evening_peak", 1.10),
    ("Butterscotch Cup 100ml", "ice_cream", "cup", 30, 20, 1.5, 180, -0.34, 0.06, 1.42, 1.38, "afternoon_peak", 1.02),
]

assert len(_RAW_ITEMS) == 60, f"Expected 60 items, got {len(_RAW_ITEMS)}"

ITEMS: list[ItemSpec] = []
for idx, row in enumerate(_RAW_ITEMS):
    name, category, unit, price, cost, base_hr, perish_days, rain_el, sal_lift, wknd_lift, promo_lift, profile, fest_sens = row
    margin = price - cost
    # Higher perishability score for shorter shelf life (log scale mapped cleanly to 0..1)
    if perish_days <= 2:
        p_score = 0.96
    elif perish_days <= 4:
        p_score = 0.85
    elif perish_days <= 14:
        p_score = 0.62
    elif perish_days <= 60:
        p_score = 0.35
    elif perish_days <= 180:
        p_score = 0.16
    else:
        p_score = 0.05
    stockout_cost = round(margin * (1.6 if category in {"dairy", "staples", "sweets", "fresh_produce"} else 1.35), 2)
    ITEMS.append(
        ItemSpec(
            item_id=f"SKU{idx + 1:03d}",
            item_idx=idx,
            name=name,
            category=category,
            unit=unit,
            price_inr=price,
            cost_inr=cost,
            base_hourly_demand=base_hr,
            perishability_days=perish_days,
            perishability_score=p_score,
            stockout_cost_inr=stockout_cost,
            rain_elasticity=rain_el,
            salary_day_lift=sal_lift,
            weekend_lift=wknd_lift,
            promo_lift=promo_lift,
            hourly_profile=profile,
            festival_sensitivity=fest_sens,
        )
    )

STORE_BY_ID: dict[str, StoreSpec] = {s.store_id: s for s in STORES}
ITEM_BY_ID: dict[str, ItemSpec] = {i.item_id: i for i in ITEMS}
STORE_BY_IDX: dict[int, StoreSpec] = {s.store_idx: s for s in STORES}
ITEM_BY_IDX: dict[int, ItemSpec] = {i.item_idx: i for i in ITEMS}
