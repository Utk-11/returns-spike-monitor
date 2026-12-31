#!/usr/bin/env python3
"""
generate_data.py - makes up five months of delivered orders and returns for an
online fashion store (15 Jul - 15 Dec 2026) and loads them into SQLite
(data/returns.db) and a CSV file. No real company's data is used.

One row = one item that reached the customer. Most are kept. Some come back,
usually 2 to 7 days later, with a reason.

Three problems are hidden in the data, and the analysis has to find them:
  1. Brand 07: the size chart on four tops is wrong from 18 Sep to 5 Oct.
  2. Brand 15: one warehouse packs the wrong item from 2 to 15 Nov.
  3. Brand 22: a small group of accounts in three pincodes claims "wrong item"
     on nearly everything it orders from 23 Nov to 5 Dec.
There is also a festive sale (9 - 15 Oct). Returns go up for every brand after
it, so it looks like a spike but is not a brand problem.

    python3 generate_data.py
"""
import csv
import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

SEED = 2026
START = date(2026, 7, 15)
DAYS = 154                                   # 15 Jul - 15 Dec 2026
SALE = (date(2026, 10, 9), date(2026, 10, 15))

# Share of delivered items that normally come back.
CATEGORY_RATE = {"Dresses": 0.27, "Jeans": 0.23, "Tops": 0.21, "Kurtas": 0.19, "Footwear": 0.18}

# Brand, items delivered on a normal day, and what it sells.
BRANDS = [
    ("Brand 01", 210, {"Tops": 0.5, "Jeans": 0.5}),      ("Brand 02", 185, {"Kurtas": 1.0}),
    ("Brand 03", 170, {"Footwear": 1.0}),                ("Brand 04", 160, {"Dresses": 0.6, "Tops": 0.4}),
    ("Brand 05", 150, {"Jeans": 0.7, "Tops": 0.3}),      ("Brand 06", 145, {"Kurtas": 0.6, "Dresses": 0.4}),
    ("Brand 07", 165, {"Tops": 0.6, "Dresses": 0.4}),    ("Brand 08", 130, {"Footwear": 1.0}),
    ("Brand 09", 125, {"Tops": 0.7, "Kurtas": 0.3}),     ("Brand 10", 120, {"Jeans": 1.0}),
    ("Brand 11", 115, {"Dresses": 1.0}),                 ("Brand 12", 110, {"Kurtas": 0.8, "Tops": 0.2}),
    ("Brand 13", 105, {"Footwear": 0.7, "Jeans": 0.3}),  ("Brand 14", 100, {"Tops": 0.5, "Dresses": 0.5}),
    ("Brand 15", 140, {"Kurtas": 0.5, "Tops": 0.5}),     ("Brand 16", 95, {"Jeans": 0.6, "Tops": 0.4}),
    ("Brand 17", 90, {"Kurtas": 1.0}),                   ("Brand 18", 85, {"Dresses": 0.5, "Kurtas": 0.5}),
    ("Brand 19", 80, {"Footwear": 1.0}),                 ("Brand 20", 75, {"Tops": 1.0}),
    ("Brand 21", 70, {"Jeans": 0.5, "Dresses": 0.5}),    ("Brand 22", 110, {"Footwear": 0.6, "Dresses": 0.4}),
    ("Brand 23", 60, {"Kurtas": 0.6, "Tops": 0.4}),      ("Brand 24", 50, {"Tops": 0.5, "Jeans": 0.5}),
    ("Brand 25", 42, {"Dresses": 1.0}),                  ("Brand 26", 36, {"Footwear": 1.0}),
    ("Brand 27", 24, {"Tops": 1.0}),                     ("Brand 28", 18, {"Kurtas": 1.0}),
    ("Brand 29", 14, {"Dresses": 0.5, "Tops": 0.5}),     ("Brand 30", 10, {"Jeans": 1.0}),
]
STYLES_PER_CATEGORY = 8
SIZES = {"Footwear": ["UK 6", "UK 7", "UK 8", "UK 9"]}     # everything else is S to XL
CLOTHES_SIZES = ["S", "M", "L", "XL"]

# Why people normally send things back.
REASONS = ["Size / fit", "Quality", "Image not matching", "Wrong item", "Changed mind"]
REASON_MIX = [0.46, 0.18, 0.14, 0.04, 0.18]

# Days between delivery and the return request (1 to 14).
LAG_DAYS = list(range(1, 15))
LAG_MIX = [10, 18, 18, 14, 11, 8, 7, 4, 3, 2.5, 1.5, 1, 1, 1]

WEEKDAY = [1.10, 1.05, 1.05, 1.0, 1.0, 1.05, 0.75]         # deliveries, Mon to Sun
WAREHOUSES = ["WH-North", "WH-South", "WH-East", "WH-West"]
PINCODES = [f"P{n:03d}" for n in range(1, 61)]             # coded, not real pincodes
COD_SHARE = 0.45
NEW_CUSTOMER_SHARE = 0.25

COLUMNS = ["order_id", "delivered_on", "brand", "category", "style", "size", "pincode", "warehouse",
           "payment", "customer_id", "customer_type", "returned_on", "return_reason"]

# The three hidden problems.
SIZE_CHART = {"brand": "Brand 07", "styles": {"B07-TOP-1", "B07-TOP-2", "B07-TOP-3", "B07-TOP-4"},
              "from": date(2026, 9, 18), "to": date(2026, 10, 5), "extra": 0.40}
MIS_PICK = {"brand": "Brand 15", "warehouse": "WH-East",
            "from": date(2026, 11, 2), "to": date(2026, 11, 15), "extra": 0.42}
CLAIMS = {"brand": "Brand 22", "pincodes": ["P047", "P048", "P052"], "accounts": 16,
          "from": date(2026, 11, 23), "to": date(2026, 12, 5), "orders_a_day": 15}


def between(day, problem):
    return problem["from"] <= day <= problem["to"]


def warehouse_for(pincode):
    """each pincode is served by one warehouse: 15 pincodes each"""
    return WAREHOUSES[(int(pincode[1:]) - 1) // 15]


def make_orders(seed=SEED):
    """returns the full list of delivered items, in delivery order"""
    rng = random.Random(seed)
    # customers who had ordered before: (id, pincode, usually pays cash on delivery)
    customers = [(f"C{n:06d}", rng.choice(PINCODES), rng.random() < COD_SHARE) for n in range(1, 40001)]
    brand_level = {name: rng.uniform(0.9, 1.1) for name, _, _ in BRANDS}   # some brands always run higher
    claimers = [(f"C{900000 + n}", CLAIMS["pincodes"][n % 3], True) for n in range(CLAIMS["accounts"])]
    rows = []

    def add(day, brand, category, style, customer, is_new, chance, forced_reason=None):
        """one delivered item; `chance` is how likely it is to come back"""
        cust_id, pincode, cod = customer
        size = rng.choices(SIZES.get(category, CLOTHES_SIZES), [0.2, 0.32, 0.3, 0.18])[0]
        returned_on, reason = "", ""
        if rng.random() < chance:
            back = day + timedelta(days=rng.choices(LAG_DAYS, LAG_MIX)[0])
            if back < START + timedelta(days=DAYS):          # later returns are not in the data yet
                returned_on = back.isoformat()
                reason = forced_reason or rng.choices(REASONS, REASON_MIX)[0]
        rows.append([f"O{len(rows) + 1:07d}", day.isoformat(), brand, category, style, size, pincode,
                     warehouse_for(pincode), "COD" if cod else "Prepaid", cust_id,
                     "New" if is_new else "Repeat", returned_on, reason])

    for d in range(DAYS):
        day = START + timedelta(days=d)
        in_sale = SALE[0] <= day <= SALE[1]
        for name, per_day, mix in BRANDS:
            items = per_day * WEEKDAY[day.weekday()] * (2.3 if in_sale else 1) * rng.gauss(1, 0.08)
            wobble = rng.gauss(1, 0.05)                      # some days are just a bit higher
            for _ in range(max(0, round(items))):
                category = rng.choices(list(mix), list(mix.values()))[0]
                style = f"B{name[-2:]}-{category[:3].upper()}-{rng.randint(1, STYLES_PER_CATEGORY)}"
                is_new = rng.random() < NEW_CUSTOMER_SHARE
                if is_new:
                    customer = (f"C{len(customers) + 1:06d}", rng.choice(PINCODES), rng.random() < COD_SHARE)
                    customers.append(customer)
                else:
                    customer = rng.choice(customers)
                chance = CATEGORY_RATE[category] * brand_level[name] * wobble
                chance *= 1.10 if customer[2] else 0.92      # cash on delivery comes back a bit more
                chance *= 1.12 if is_new else 0.96
                chance *= 1.25 if in_sale else 1             # impulse buys, two sizes ordered at once
                reason = None
                extra = 0
                if name == SIZE_CHART["brand"] and style in SIZE_CHART["styles"] and between(day, SIZE_CHART):
                    extra, why = SIZE_CHART["extra"], "Size / fit"
                if name == MIS_PICK["brand"] and warehouse_for(customer[1]) == MIS_PICK["warehouse"] and between(day, MIS_PICK):
                    extra, why = MIS_PICK["extra"], "Wrong item"
                if extra and rng.random() < extra:
                    chance, reason = 1, why                  # this one comes back because of the problem
                add(day, name, category, style, customer, is_new, chance, reason)
            if name == CLAIMS["brand"] and between(day, CLAIMS):
                for _ in range(CLAIMS["orders_a_day"]):
                    category = rng.choices(list(mix), list(mix.values()))[0]
                    style = f"B22-{category[:3].upper()}-{rng.randint(1, STYLES_PER_CATEGORY)}"
                    add(day, name, category, style, rng.choice(claimers), False, 0.93, "Wrong item")
    return rows


def load(con, rows):
    """puts the orders into a SQLite database"""
    con.execute("DROP TABLE IF EXISTS orders")
    con.execute(f"CREATE TABLE orders ({', '.join(c + ' TEXT' for c in COLUMNS)})")
    con.executemany(f"INSERT INTO orders VALUES ({', '.join('?' * len(COLUMNS))})",
                    [[v if v != "" else None for v in r] for r in rows])
    con.execute("CREATE INDEX by_delivery ON orders (brand, delivered_on)")
    con.execute("CREATE INDEX by_return ON orders (brand, returned_on)")
    con.commit()


def main():
    rows = make_orders()
    data = Path(__file__).parent / "data"
    data.mkdir(exist_ok=True)
    with open(data / "orders.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(COLUMNS)
        w.writerows(rows)
    db = data / "returns.db"
    db.unlink(missing_ok=True)
    con = sqlite3.connect(db)
    load(con, rows)
    con.close()
    back = sum(1 for r in rows if r[11])
    print(f"{len(rows):,} items delivered, {back:,} returned so far ({back / len(rows):.1%})")


if __name__ == "__main__":
    main()
