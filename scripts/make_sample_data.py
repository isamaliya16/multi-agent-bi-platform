"""Synthetic sales data with a planted decline: the North region and the Widgets product fall in Q3 2026."""
import csv
import random
from datetime import date, timedelta
from pathlib import Path

random.seed(7)
out = Path(__file__).resolve().parents[1] / "evaluation" / "datasets" / "sales_2026.csv"
with out.open("w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["order_date", "region", "product", "channel", "customer_id", "units", "revenue"])
    day = date(2026, 1, 1)
    while day <= date(2026, 9, 30):
        for region in ["North", "South", "East", "West"]:
            for product, price in [("Widgets", 120), ("Gadgets", 80), ("Services", 200)]:
                decline = day >= date(2026, 7, 1) and region == "North" and product == "Widgets"
                units = max(0, int(random.gauss(3 if decline else 10, 1.5)))
                if units:
                    w.writerow([day.isoformat(), region, product, random.choice(["Online", "Partner"]),
                                f"C{random.randint(1, 400):04d}", units, units * price])
        day += timedelta(days=3)
print(out)
