from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime, timedelta
import sqlite3
import uuid
import os

import json

MARKET_CAP_MEAL = 200.0        # ceiling per plate, benchmarked to local market / other platforms
MARKET_CAP_TIFFIN_MONTH = 3000.0  # ceiling per subscriber per month (tune from market data)

app = FastAPI(
    title="Aapnapan - Feed-ID Hyperlocal Connector API",
    description="Zero-Asset Connector Platform: Feed-ID + Distance Formula + Rapido Captain Pass + Multi-Buyer Anti-Scam",
    version="3.0.0"
)

# Enable CORS so Frontend talks smoothly with Backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

DB_NAME = "aapnapan_v3.db"


# =====================================================================
# 1. DATABASE SETUP & AUTO-SEEDER (SAVITA AUNTY & SAM DEMO READY!)
# =====================================================================
def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def init_and_seed_db():
    conn = get_db()
    cur = conn.cursor()

    # Table 1: 1-Time Feed-IDs (Zero Intern, Instant OTP + UPI Onboarding)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS feed_ids (
            feed_id TEXT PRIMARY KEY,
            cook_name TEXT NOT NULL,
            area_name TEXT NOT NULL,
            upi_id TEXT NOT NULL,
            rating REAL DEFAULT 4.8,
            total_ratings INTEGER DEFAULT 12,
            is_active INTEGER DEFAULT 1
        )
    """)

    # Table 2: Live Meals (List Anytime, 4-Hour Auto-Vanish, BYOT / Foil)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS meals (
            meal_id TEXT PRIMARY KEY,
            feed_id TEXT NOT NULL,
            cook_name TEXT NOT NULL,
            area_name TEXT NOT NULL,
            dish_name TEXT NOT NULL,
            portion_details TEXT NOT NULL,
            price_inr REAL NOT NULL,
            plates_left INTEGER NOT NULL,
            packaging_note TEXT NOT NULL,
            cooked_at_label TEXT NOT NULL,
            expires_at_iso TEXT NOT NULL,
            cook_rating REAL NOT NULL,
            happy_buyers_count INTEGER DEFAULT 2,
            scam_flags_count INTEGER DEFAULT 0
        )
    """)

    # Table 3: Orders & Unit Economics Log
    cur.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            order_id TEXT PRIMARY KEY,
            meal_id TEXT NOT NULL,
            customer_name TEXT NOT NULL,
            plates INTEGER NOT NULL,
            distance_km REAL NOT NULL,
            delivery_mode TEXT NOT NULL,
            food_total_inr REAL NOT NULL,
            delivery_fee_inr REAL NOT NULL,
            platform_fee_inr REAL NOT NULL,
            customer_paid_inr REAL NOT NULL,
            cook_upi_payout_inr REAL NOT NULL,
            rider_earning_inr REAL NOT NULL,
            aapnapan_net_profit_inr REAL NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    # Table 4: Rapido-Style Rider Captain Passes (Digital Product Revenue)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS rider_passes (
            pass_id TEXT PRIMARY KEY,
            rider_name TEXT NOT NULL,
            vehicle_type TEXT NOT NULL,
            pass_fee_inr REAL DEFAULT 19.0,
            activated_at TEXT NOT NULL
        )
    """)

    # Auto-seed default kitchens & meals if empty
    count = cur.execute("SELECT COUNT(*) FROM meals").fetchone()[0]
    if count == 0:
        seed_default_data(conn)

    conn.commit()
    conn.close()


def seed_default_data(conn: sqlite3.Connection):
    cur = conn.cursor()
    cur.execute("DELETE FROM feed_ids")
    cur.execute("DELETE FROM meals")

    cooks = [
        ("savita.kitchen@aapnapan", "Savita Aunty", "Shanti Vihar Colony (Gate 1)", "savita@okaxis", 4.9, 28),
        ("meena.home@aapnapan", "Meena Verma Aunty", "Teachers Colony, Block B", "meenaverma@ybl", 4.8, 19),
        ("kavita.rasoi@aapnapan", "Kavita Tiwary", "Anandpuri Society, Near Tapri", "kavita@icici", 4.7, 14),
        ("rekha.handi@aapnapan", "Rekha Sharma", "Patliputra Greens Apartment", "rekha@sbi", 4.9, 34),
    ]
    cur.executemany("""
        INSERT INTO feed_ids (feed_id, cook_name, area_name, upi_id, rating, total_ratings, is_active)
        VALUES (?, ?, ?, ?, ?, ?, 1)
    """, cooks)

    exp_iso = (datetime.now() + timedelta(hours=4)).isoformat()
    sample_meals = [
        (
            "MEAL_SAVITA_39",
            "savita.kitchen@aapnapan",
            "Savita Aunty",
            "Shanti Vihar Colony",
            "Jeera Aloo + 4 Garma-Garam Puri + Dahi",
            "100 ml Jeera Aloo Sabzi + 4 Fresh Puris + 50 ml Dahi (Serves 1)",
            39.0,
            4,
            "Home Silver Foil Pack OR Bring Your Own Tiffin (BYOT)",
            "Cooked Fresh at 8:15 AM",
            exp_iso,
            4.9,
            2,
            0
        ),
        (
            "MEAL_MEENA_59",
            "meena.home@aapnapan",
            "Meena Verma Aunty",
            "Teachers Colony",
            "Early Lunch: Arhar Dal Tadka + Jeera Rice + 4 Rotis",
            "150 ml Thick Dal + Rice Bowl + 4 Chakki Rotis + Achar (Serves 1)",
            59.0,
            3,
            "Packed in Home Foil / Panni (Or Bring Own Tiffin)",
            "Cooked Fresh at 9:30 AM (Early Family Lunch)",
            exp_iso,
            4.8,
            3,
            0
        ),
        (
            "MEAL_KAVITA_49",
            "kavita.rasoi@aapnapan",
            "Kavita Tiwary",
            "Anandpuri Society",
            "2 Stuffed Aloo Parathas + Amul Butter + Curd",
            "2 Heavy Aloo Parathas + Dahi Katori + Dhaniya Chutney (Serves 1)",
            49.0,
            5,
            "Home Aluminium Foil Wrap",
            "Cooked Fresh at 8:45 AM",
            exp_iso,
            4.7,
            4,
            0
        ),
        (
            "MEAL_REKHA_129",
            "rekha.handi@aapnapan",
            "Rekha Sharma",
            "Patliputra Greens",
            "Weekend Family Combo: Matar Paneer + Dal Fry + 8 Rotis + Rice",
            "300 ml Matar Paneer + 250 ml Dal + 8 Soft Rotis + Rice (Serves 2-3)",
            129.0,
            2,
            "Packed in Clean Home Containers (Above ₹99 = FREE Delivery <=3km!)",
            "Cooked Fresh at 11:00 AM",
            exp_iso,
            4.9,
            5,
            0
        ),
    ]
    cur.executemany("""
        INSERT INTO meals (
            meal_id, feed_id, cook_name, area_name, dish_name, portion_details,
            price_inr, plates_left, packaging_note, cooked_at_label, expires_at_iso,
            cook_rating, happy_buyers_count, scam_flags_count
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, sample_meals)


@app.on_event("startup")
def on_startup():
    init_and_seed_db()
    migrate_v4()


# =====================================================================
# 2. DYNAMIC DELIVERY FORMULA & PROFIT ENGINE
# =====================================================================
def calculate_order_economics(
    unit_price: float,
    plates: int,
    distance_km: float,
    delivery_mode: str  # "SELF_PICKUP" or "RIDER_DELIVERY"
) -> dict:
    """
    Implements the exact Aapnapan Pricing & Delivery Formula:
    1. Self-Pickup within 2 km = ₹0 Delivery Fee.
    2. Order Value > ₹99 (up to 3 km) = ₹0 Delivery Fee (Paid to rider from our cut).
    3. 0 - 2 km Rider Delivery (for orders <= ₹99) = ₹15 Base Rider Fee.
    4. 2 - 7 km Distance Formula = ₹15 + ₹3 * (D - 2).
    5. > 7 km Extra Surge Formula = ₹30 + ₹6 * (D - 7).
    """
    food_total = round(unit_price * plates, 2)
    platform_handling_fee = 5.0 if food_total <= 99 else 7.0
    aapnapan_commission = round(food_total * 0.15, 2)  # 15% Feed-ID service cut
    cook_upi_payout = round(food_total - aapnapan_commission, 2)  # 85% to Aunty

    if delivery_mode == "SELF_PICKUP":
        customer_delivery_fee = 0.0
        rider_payout = 0.0
        formula_used = "Self-Pickup / BYOT Mode (₹0 Delivery Fee)"
    else:
        if food_total > 99.0 and distance_km <= 3.0:
            customer_delivery_fee = 0.0
            rider_payout = 12.0  # Funded from platform cut on >₹99 order
            formula_used = "Order > ₹99 Free Delivery Unlock (₹0 Fee up to 3 km!)"
        elif distance_km <= 2.0:
            customer_delivery_fee = 15.0
            rider_payout = 15.0
            formula_used = "≤2 km Doorstep Rider Base Fee (₹15 goes 100% to Rider; Add items >₹99 for FREE delivery!)"
        elif distance_km <= 7.0:
            customer_delivery_fee = round(15.0 + 3.0 * (distance_km - 2.0), 1)
            rider_payout = customer_delivery_fee
            formula_used = f"2–7 km Formula: ₹15 + ₹3 × ({distance_km} - 2) = ₹{customer_delivery_fee}"
        else:
            customer_delivery_fee = round(30.0 + 6.0 * (distance_km - 7.0), 1)
            rider_payout = customer_delivery_fee
            formula_used = f">7 km Long-Distance Surge: ₹30 + ₹6 × ({distance_km} - 7) = ₹{customer_delivery_fee}"

    customer_total_payable = round(food_total + platform_handling_fee + customer_delivery_fee, 2)
    aapnapan_gross = round(aapnapan_commission + platform_handling_fee + customer_delivery_fee, 2)
    aapnapan_net_profit = round(aapnapan_gross - rider_payout, 2)

    return {
        "food_total_inr": food_total,
        "platform_handling_fee_inr": platform_handling_fee,
        "customer_delivery_fee_inr": customer_delivery_fee,
        "customer_total_payable_inr": customer_total_payable,
        "cook_upi_payout_85pct_inr": cook_upi_payout,
        "aapnapan_commission_15pct_inr": aapnapan_commission,
        "rider_100pct_delivery_earning_inr": rider_payout,
        "aapnapan_net_profit_inr": aapnapan_net_profit,
        "formula_explanation": formula_used
    }


# =====================================================================
# 3. REQUEST SCHEMAS
# =====================================================================
class CreateMealRequest(BaseModel):
    cook_name: str = Field(..., example="Savita Aunty")
    area_name: str = Field(..., example="Shanti Vihar Colony")
    upi_id: str = Field(..., example="savita@okaxis")
    dish_name: str = Field(..., example="Jeera Aloo + 4 Puri + Dahi")
    portion_details: str = Field(..., example="100 ml Sabzi, 4 Puri, 50 ml Dahi (Serves 1)")
    price_inr: float = Field(..., ge=29.0, le=999.0)
    plates_left: int = Field(..., ge=1, le=15)
    packaging_note: str = Field("Home Silver Foil OR Bring Your Own Tiffin (BYOT)")
    cooked_at_label: str = Field("Cooked Fresh Just Now")


class PlaceOrderRequest(BaseModel):
    meal_id: str
    customer_name: str = Field("Sam")
    plates: int = Field(1, ge=1, le=10)
    distance_km: float = Field(1.5, ge=0.2, le=12.0)
    delivery_mode: str = Field("SELF_PICKUP")  # "SELF_PICKUP" or "RIDER_DELIVERY"
    dietary_note: str = Field(..., min_length=1, max_length=200)  # COMPULSORY spice/diet box


class BuyerConsensusRequest(BaseModel):
    meal_id: str
    action: str  # "RATE_5_STAR" or "REPORT_STALE_SCAM_ATTEMPT"


class RiderPassRequest(BaseModel):
    rider_name: str = Field("Raju (College Scooty Rider)")
    vehicle_type: str = Field("Scooty / Bike")


# =====================================================================
# 4. API ROUTES
# =====================================================================
@app.get("/", include_in_schema=False)
def serve_frontend():
    html_path = os.path.join(os.path.dirname(__file__), "index.html")
    if os.path.exists(html_path):
        return FileResponse(html_path)
    return {"message": "index.html not found! Create index.html in the same folder."}


@app.get("/api/meals")
def get_live_meals():
    conn = get_db()
    rows = conn.execute("""SELECT m.*, COALESCE(f.rating, m.cook_rating) AS cook_rating FROM meals m
        LEFT JOIN feed_ids f ON f.feed_id = m.feed_id
        WHERE m.plates_left > 0 AND m.expires_at_iso > ? AND COALESCE(f.is_active, 1) = 1
        ORDER BY m.price_inr ASC""", (datetime.now().isoformat(),)).fetchall()
    conn.close()
    return {"meals": [dict(r) for r in rows]}


@app.get("/api/quote")
def preview_price_formula(unit_price: float, plates: int, distance_km: float, delivery_mode: str):
    return calculate_order_economics(unit_price, plates, distance_km, delivery_mode)


@app.post("/api/meals/create")
def list_new_meal(payload: CreateMealRequest):
    capped = payload.price_inr > MARKET_CAP_MEAL
    payload.price_inr = min(payload.price_inr, MARKET_CAP_MEAL)
    conn = get_db()
    clean_handle = payload.cook_name.lower().split()[0]
    feed_id = f"{clean_handle}.{uuid.uuid4().hex[:3]}@aapnapan"
    meal_id = f"MEAL_{uuid.uuid4().hex[:5].upper()}"
    exp_iso = (datetime.now() + timedelta(hours=4)).isoformat()

    conn.execute("""
        INSERT OR IGNORE INTO feed_ids (feed_id, cook_name, area_name, upi_id, rating, total_ratings, is_active)
        VALUES (?, ?, ?, ?, 5.0, 1, 1)
    """, (feed_id, payload.cook_name, payload.area_name, payload.upi_id))

    conn.execute("UPDATE feed_ids SET fssai_due_inr = 100 WHERE feed_id = ?", (feed_id,))  # Form-A fee, collected in Rs10 slices
    conn.execute("""
        INSERT INTO meals (
            meal_id, feed_id, cook_name, area_name, dish_name, portion_details,
            price_inr, plates_left, packaging_note, cooked_at_label, expires_at_iso,
            cook_rating, happy_buyers_count, scam_flags_count
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 5.0, 1, 0)
    """, (
        meal_id, feed_id, payload.cook_name, payload.area_name, payload.dish_name,
        payload.portion_details, payload.price_inr, payload.plates_left,
        payload.packaging_note, payload.cooked_at_label, exp_iso
    ))
    conn.commit()
    conn.close()
    return {"status": "LIVE", "feed_id": feed_id, "meal_id": meal_id, "listed_price_inr": payload.price_inr,
            "price_capped": capped, "market_cap_inr": MARKET_CAP_MEAL, "expires_in_hours": 4}


@app.post("/api/orders/place")
def place_order(payload: PlaceOrderRequest):
    conn = get_db()
    meal = conn.execute("SELECT * FROM meals WHERE meal_id = ?", (payload.meal_id,)).fetchone()
    if not meal or meal["plates_left"] < payload.plates:
        conn.close()
        raise HTTPException(status_code=400, detail="Not enough plates left with Aunty!")

    eco = calculate_order_economics(
        meal["price_inr"], payload.plates, payload.distance_km, payload.delivery_mode
    )

    fs = conn.execute("SELECT fssai_due_inr FROM feed_ids WHERE feed_id = ?", (meal["feed_id"],)).fetchone()
    fssai_cut = min(10.0, (fs["fssai_due_inr"] or 0) if fs else 0)
    eco["cook_upi_payout_85pct_inr"] = round(eco["cook_upi_payout_85pct_inr"] - fssai_cut, 2)
    eco["fssai_installment_inr"] = fssai_cut
    order_id = f"ORD_{uuid.uuid4().hex[:5].upper()}"
    conn.execute("UPDATE meals SET plates_left = plates_left - ? WHERE meal_id = ?",
                 (payload.plates, payload.meal_id))

    conn.execute("""
        INSERT INTO orders (
            order_id, meal_id, customer_name, plates, distance_km, delivery_mode,
            food_total_inr, delivery_fee_inr, platform_fee_inr, customer_paid_inr,
            cook_upi_payout_inr, rider_earning_inr, aapnapan_net_profit_inr, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        order_id, payload.meal_id, payload.customer_name, payload.plates,
        payload.distance_km, payload.delivery_mode, eco["food_total_inr"],
        eco["customer_delivery_fee_inr"], eco["platform_handling_fee_inr"],
        eco["customer_total_payable_inr"], eco["cook_upi_payout_85pct_inr"],
        eco["rider_100pct_delivery_earning_inr"], eco["aapnapan_net_profit_inr"],
        datetime.now().strftime("%I:%M %p")
    ))
    conn.execute("UPDATE orders SET dietary_note=?, fssai_installment_inr=? WHERE order_id=?", (payload.dietary_note.strip(), fssai_cut, order_id))
    if fssai_cut:
        conn.execute("UPDATE feed_ids SET fssai_due_inr = fssai_due_inr - ? WHERE feed_id = ?", (fssai_cut, meal["feed_id"]))
    conn.commit()
    conn.close()
    return {"dietary_note": payload.dietary_note.strip(), "order_id": order_id, "dish_name": meal["dish_name"], "cook_name": meal["cook_name"], "economics": eco}


@app.post("/api/consensus/check")
def check_buyer_consensus(payload: BuyerConsensusRequest):
    conn = get_db()
    meal = conn.execute("SELECT * FROM meals WHERE meal_id = ?", (payload.meal_id,)).fetchone()
    if not meal:
        conn.close()
        raise HTTPException(status_code=404, detail="Meal not found")

    happy = meal["happy_buyers_count"]
    flags = meal["scam_flags_count"]

    if payload.action == "RATE_5_STAR":
        happy += 1
        adjust_cook_rating(conn, meal["feed_id"], 0.05)
        conn.execute("UPDATE meals SET happy_buyers_count = ? WHERE meal_id = ?", (happy, payload.meal_id))
        conn.commit()
        conn.close()
        return {
            "verdict": "GENUINE_5_STAR_ADDED",
            "message": f"👍 {happy} buyers rated this meal 5★! Aunty's Feed-ID trust score boosted."
        }
    else:
        flags += 1
        paused = False
        if not (happy >= 2 and flags == 1):
            paused = adjust_cook_rating(conn, meal["feed_id"], -0.6)
        conn.execute("UPDATE meals SET scam_flags_count = ? WHERE meal_id = ?", (flags, payload.meal_id))
        conn.commit()
        conn.close()
        if happy >= 2 and flags == 1:
            return {
                "verdict": "FAKE_REFUND_SCAM_BLOCKED",
                "message": f"🛡️ MULTI-BUYER CONSENSUS TRIGGERED: {happy} other buyers ate the exact same batch and rated it 5★! Single fake 'stale food' refund claim REJECTED. Savita Aunty's ₹33 payout is 100% protected!"
            }
        return {
            "verdict": "UNDER_SPOT_REVIEW",
            "message": "Multiple flags received. " + ("Feed-ID auto-paused: rating fell below 3.5." if paused else "Rating reduced; under spot review.")
        }


@app.post("/api/riders/buy-pass")
def activate_rider_pass(payload: RiderPassRequest):
    conn = get_db()
    pass_id = f"PASS_{uuid.uuid4().hex[:5].upper()}"
    conn.execute("""
        INSERT INTO rider_passes (pass_id, rider_name, vehicle_type, pass_fee_inr, activated_at)
        VALUES (?, ?, ?, 19.0, ?)
    """, (pass_id, payload.rider_name, payload.vehicle_type, datetime.now().strftime("%I:%M %p")))
    conn.commit()
    conn.close()
    return {
        "pass_id": pass_id,
        "rider_name": payload.rider_name,
        "pass_price_inr": 19.0,
        "benefit": "0% Commission Cut! Rider keeps 100% of all customer delivery fees (₹15–₹45/order) all day!"
    }


@app.get("/api/dashboard/stats")
def get_live_stats():
    conn = get_db()
    orders = conn.execute("SELECT * FROM orders ORDER BY rowid DESC").fetchall()
    passes = conn.execute("SELECT * FROM rider_passes").fetchall()
    tiffin_profit = (conn.execute("SELECT COALESCE(SUM(fee_inr),0) FROM tiffin_subs").fetchone()[0])
    conn.close()

    order_profit = sum(o["aapnapan_net_profit_inr"] for o in orders)
    pass_profit = len(passes) * 19.0
    return {
        "total_orders": len(orders),
        "active_rider_passes": len(passes),
        "order_service_profit_inr": round(order_profit, 2),
        "rider_pass_product_revenue_inr": round(pass_profit, 2),
        "tiffin_commission_inr": round(tiffin_profit, 2),
        "total_aapnapan_net_profit_inr": round(order_profit + pass_profit + tiffin_profit, 2),
        "recent_orders": [dict(o) for o in orders[:5]]
    }


@app.post("/api/demo/reset")
def reset_demo_data():
    conn = get_db()
    conn.execute("DELETE FROM orders")
    conn.execute("DELETE FROM rider_passes")
    seed_default_data(conn)
    conn.execute("DELETE FROM tiffin_subs"); conn.execute("DELETE FROM tiffin_chat"); conn.execute("DELETE FROM tiffins")
    seed_tiffins(conn)
    conn.commit()
    conn.close()
    return {"status": "DEMO_RESET_COMPLETE"}


# =====================================================================
# 5. v4: GUARDRAILS + MODE B MICRO-TIFFIN (3-4 subscribers, sick-day backup)
# =====================================================================
def adjust_cook_rating(conn, feed_id, delta):
    """Neighbour-rating engine: below 3.5 stars the Feed-ID is auto-paused. Returns True if paused."""
    row = conn.execute("SELECT rating FROM feed_ids WHERE feed_id = ?", (feed_id,)).fetchone()
    if not row:
        return False
    new = round(max(1.0, min(5.0, row["rating"] + delta)), 2)
    paused = new < 3.5
    conn.execute("UPDATE feed_ids SET rating = ?, is_active = ? WHERE feed_id = ?", (new, 0 if paused else 1, feed_id))
    return paused


def _try(conn, sql):
    try:
        conn.execute(sql)
    except sqlite3.OperationalError:
        pass  # column already exists


def migrate_v4():
    conn = get_db()
    _try(conn, "ALTER TABLE feed_ids ADD COLUMN fssai_due_inr REAL DEFAULT 0")
    _try(conn, "ALTER TABLE orders ADD COLUMN dietary_note TEXT DEFAULT ''")
    _try(conn, "ALTER TABLE orders ADD COLUMN fssai_installment_inr REAL DEFAULT 0")
    conn.execute("""CREATE TABLE IF NOT EXISTS tiffins (
        tiffin_id TEXT PRIMARY KEY, cook_name TEXT, area_name TEXT, upi_id TEXT, rating REAL DEFAULT 4.8,
        seats_max INTEGER, monthly_price_inr REAL, menu_json TEXT, is_sick_today INTEGER DEFAULT 0,
        backup_tiffin_id TEXT, chat_enabled INTEGER DEFAULT 1)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS tiffin_subs (
        sub_id TEXT PRIMARY KEY, tiffin_id TEXT, subscriber_name TEXT, dietary_note TEXT,
        monthly_paid_inr REAL, fee_inr REAL, cook_payout_inr REAL, sick_days_used INTEGER DEFAULT 0, created_at TEXT)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS tiffin_chat (
        id INTEGER PRIMARY KEY AUTOINCREMENT, tiffin_id TEXT, sender TEXT, text TEXT, ts TEXT)""")
    if conn.execute("SELECT COUNT(*) FROM tiffins").fetchone()[0] == 0:
        seed_tiffins(conn)
    # shipped DB may hold expired demo meals -> reseed so the demo is never empty
    live = conn.execute("SELECT COUNT(*) FROM meals WHERE expires_at_iso > ?", (datetime.now().isoformat(),)).fetchone()[0]
    if live == 0:
        seed_default_data(conn)
    conn.commit()
    conn.close()


def seed_tiffins(conn):
    menu = ["Mon: Dal + Rice + 3 Roti + Sabzi", "Tue: Rajma Chawal + Salad", "Wed: Kadhi + Rice + Roti",
            "Thu: Chole + 3 Roti + Raita", "Fri: Veg Pulao + Dahi", "Sat: Paneer + 3 Roti + Dal", "Sun: Khichdi + Papad"]
    rows = [("TIF_SAV01", "Savita Aunty", "Shanti Vihar Colony", "savita@okaxis", 4.8, 4, 2000.0),
            ("TIF_MEE01", "Meena Aunty", "Shanti Vihar Colony", "meena@oksbi", 4.7, 4, 1900.0),
            ("TIF_REK01", "Rekha Ji", "Green Park Society", "rekha@okhdfc", 4.9, 3, 2200.0)]
    for t in rows:
        conn.execute("INSERT INTO tiffins (tiffin_id,cook_name,area_name,upi_id,rating,seats_max,monthly_price_inr,menu_json) VALUES (?,?,?,?,?,?,?,?)",
                     (*t, json.dumps(menu)))
    for i, n in enumerate(["Aman (PG)", "Neha (Hostel)"]):
        _add_sub(conn, "TIF_SAV01", n, "Less oil, no green chilli", 2000.0)


def _add_sub(conn, tiffin_id, name, note, price):
    fee = round(price * 0.12, 2)  # 12% platform fee on micro-tiffin
    conn.execute("INSERT INTO tiffin_subs VALUES (?,?,?,?,?,?,?,0,?)",
                 (f"SUB_{uuid.uuid4().hex[:5].upper()}", tiffin_id, name, note, price, fee, round(price - fee, 2), datetime.now().strftime("%d %b %Y")))
    return fee


class TiffinCreate(BaseModel):
    cook_name: str
    area_name: str
    upi_id: str
    monthly_price_inr: float = Field(..., ge=500)
    seats_max: int = Field(..., ge=1, le=4)   # micro-tiffin = 3-4 people max
    menu: list[str] = Field(..., min_length=1, max_length=31)  # advance menu is mandatory
    chat_enabled: bool = True


class TiffinSubscribe(BaseModel):
    tiffin_id: str
    subscriber_name: str = "Sam"
    dietary_note: str = Field(..., min_length=1, max_length=200)


class SickToggle(BaseModel):
    tiffin_id: str
    sick: bool


class ChatToggle(BaseModel):
    tiffin_id: str
    enabled: bool


class ChatMsg(BaseModel):
    tiffin_id: str
    sender: str
    text: str = Field(..., min_length=1, max_length=300)


def _tiffin_dict(conn, r):
    d = dict(r)
    d["menu"] = json.loads(d.pop("menu_json"))
    subs = conn.execute("SELECT subscriber_name, dietary_note, sick_days_used FROM tiffin_subs WHERE tiffin_id = ?", (d["tiffin_id"],)).fetchall()
    d["subscribers"] = [dict(x) for x in subs]
    d["seats_left"] = d["seats_max"] - len(subs)
    if d["backup_tiffin_id"]:
        b = conn.execute("SELECT cook_name FROM tiffins WHERE tiffin_id = ?", (d["backup_tiffin_id"],)).fetchone()
        d["backup_cook_name"] = b["cook_name"] if b else None
    return d


@app.get("/api/tiffins")
def list_tiffins():
    conn = get_db()
    out = [_tiffin_dict(conn, r) for r in conn.execute("SELECT * FROM tiffins WHERE rating >= 3.5 ORDER BY rating DESC").fetchall()]
    conn.close()
    return {"tiffins": out, "market_cap_per_month_inr": MARKET_CAP_TIFFIN_MONTH}


@app.post("/api/tiffins/create")
def create_tiffin(p: TiffinCreate):
    price = min(p.monthly_price_inr, MARKET_CAP_TIFFIN_MONTH)
    tid = f"TIF_{uuid.uuid4().hex[:5].upper()}"
    conn = get_db()
    conn.execute("INSERT INTO tiffins (tiffin_id,cook_name,area_name,upi_id,rating,seats_max,monthly_price_inr,menu_json,chat_enabled) VALUES (?,?,?,?,4.5,?,?,?,?)",
                 (tid, p.cook_name, p.area_name, p.upi_id, p.seats_max, price, json.dumps(p.menu), int(p.chat_enabled)))
    conn.commit()
    conn.close()
    return {"tiffin_id": tid, "listed_price_inr": price, "price_capped": price < p.monthly_price_inr}


@app.post("/api/tiffins/subscribe")
def subscribe_tiffin(p: TiffinSubscribe):
    conn = get_db()
    t = conn.execute("SELECT * FROM tiffins WHERE tiffin_id = ?", (p.tiffin_id,)).fetchone()
    if not t:
        conn.close(); raise HTTPException(404, "Micro-Tiffin not found")
    taken = conn.execute("SELECT COUNT(*) FROM tiffin_subs WHERE tiffin_id = ?", (p.tiffin_id,)).fetchone()[0]
    if taken >= t["seats_max"]:
        conn.close(); raise HTTPException(400, "All seats full: Micro-Tiffin is capped at 3-4 people!")
    fee = _add_sub(conn, p.tiffin_id, p.subscriber_name, p.dietary_note.strip(), t["monthly_price_inr"])
    conn.commit(); conn.close()
    return {"monthly_paid_inr": t["monthly_price_inr"], "aapnapan_fee_12pct_inr": fee,
            "cook_payout_88pct_inr": round(t["monthly_price_inr"] - fee, 2), "seats_left": t["seats_max"] - taken - 1}


@app.post("/api/tiffins/sick")
def sick_day_backup(p: SickToggle):
    """Cluster Backup Engine: cook taps 'Sick today' -> subscribers re-routed to best 4.5+ cook in same neighbourhood."""
    conn = get_db()
    t = conn.execute("SELECT * FROM tiffins WHERE tiffin_id = ?", (p.tiffin_id,)).fetchone()
    if not t:
        conn.close(); raise HTTPException(404, "Micro-Tiffin not found")
    if not p.sick:
        conn.execute("UPDATE tiffins SET is_sick_today = 0, backup_tiffin_id = NULL WHERE tiffin_id = ?", (p.tiffin_id,))
        conn.commit(); conn.close()
        return {"status": "BACK_ON_DUTY", "message": "Welcome back! Subscribers return to your kitchen."}
    b = conn.execute("""SELECT * FROM tiffins WHERE area_name = ? AND tiffin_id != ? AND is_sick_today = 0 AND rating >= 4.5
                        ORDER BY rating DESC LIMIT 1""", (t["area_name"], p.tiffin_id)).fetchone()
    subs = conn.execute("SELECT COUNT(*) FROM tiffin_subs WHERE tiffin_id = ?", (p.tiffin_id,)).fetchone()[0]
    if not b:
        conn.execute("UPDATE tiffins SET is_sick_today = 1 WHERE tiffin_id = ?", (p.tiffin_id,))
        conn.commit(); conn.close()
        return {"status": "NO_BACKUP", "message": "No 4.5+ cook free nearby. Today's pro-rata amount will be refunded to wallets.", "subscribers_affected": subs}
    day_rate = round(t["monthly_price_inr"] / 30.0, 2)           # pro-rata per subscriber per day
    backup_pay = round(day_rate * 0.88 * subs, 2)
    conn.execute("UPDATE tiffins SET is_sick_today = 1, backup_tiffin_id = ? WHERE tiffin_id = ?", (b["tiffin_id"], p.tiffin_id))
    conn.execute("UPDATE tiffin_subs SET sick_days_used = sick_days_used + 1 WHERE tiffin_id = ?", (p.tiffin_id,))
    conn.commit(); conn.close()
    return {"status": "BACKUP_ASSIGNED", "backup_cook": b["cook_name"], "backup_rating": b["rating"], "subscribers_rerouted": subs,
            "pro_rata_per_sub_per_day_inr": day_rate, "backup_cook_earns_today_inr": backup_pay,
            "message": f"Rest well! {subs} subscriber(s) will eat from {b['cook_name']} ({b['rating']}★) today. Paid from the pro-rata wallet."}


@app.post("/api/tiffins/chat-toggle")
def chat_toggle(p: ChatToggle):
    conn = get_db()
    conn.execute("UPDATE tiffins SET chat_enabled = ? WHERE tiffin_id = ?", (int(p.enabled), p.tiffin_id))
    conn.commit(); conn.close()
    return {"chat_enabled": p.enabled}


@app.get("/api/tiffins/{tiffin_id}/chat")
def get_chat(tiffin_id: str):
    conn = get_db()
    rows = conn.execute("SELECT sender, text, ts FROM tiffin_chat WHERE tiffin_id = ? ORDER BY id", (tiffin_id,)).fetchall()
    conn.close()
    return {"messages": [dict(r) for r in rows]}


@app.post("/api/tiffins/chat")
def send_chat(p: ChatMsg):
    """Text-only 'Talk with Cook'. No phone numbers shared. Fully controlled by the cook's toggle."""
    conn = get_db()
    t = conn.execute("SELECT chat_enabled FROM tiffins WHERE tiffin_id = ?", (p.tiffin_id,)).fetchone()
    if not t:
        conn.close(); raise HTTPException(404, "Micro-Tiffin not found")
    if not t["chat_enabled"]:
        conn.close(); raise HTTPException(403, "Cook has turned 'Talk with Cook' OFF. Please read the spice note she sees instead.")
    conn.execute("INSERT INTO tiffin_chat (tiffin_id, sender, text, ts) VALUES (?,?,?,?)",
                 (p.tiffin_id, p.sender, p.text.strip(), datetime.now().strftime("%I:%M %p")))
    conn.commit(); conn.close()
    return {"status": "SENT"}


@app.get("/api/cook/orders")
def cook_order_screen(cook_name: Optional[str] = None):
    """Cook's order screen: every order shows the compulsory spice/diet note BEFORE packing."""
    conn = get_db()
    q = "SELECT o.order_id, o.customer_name, o.plates, o.dietary_note, o.created_at, m.dish_name, m.cook_name FROM orders o JOIN meals m ON m.meal_id = o.meal_id"
    rows = conn.execute(q + (" WHERE m.cook_name = ?" if cook_name else "") + " ORDER BY o.rowid DESC LIMIT 8", (cook_name,) if cook_name else ()).fetchall()
    conn.close()
    return {"orders": [dict(r) for r in rows]}
