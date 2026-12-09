#!/usr/bin/env python3
"""
Cutting Stock Optimizer
=======================
Finds the minimum-cost combination of stock bars to cut all required pieces.
Uses pattern-based ILP (PuLP / CBC solver).

Each "pattern" is a subset of pieces that physically fit inside one bar.
The ILP selects the cheapest set of patterns that covers every piece exactly once.
"""

import sys, subprocess
from itertools import combinations
from collections import defaultdict

try:
    import pulp
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "pulp",
                           "--break-system-packages", "-q"])
    import pulp

# ── Input Data ────────────────────────────────────────────────────────────────

PIECE_DATA = [
    # (number, length_mm, overhang_mm, total_required_mm)
    ( 1, 1360, 55, 1415),
    ( 2, 1350, 55, 1405),
    ( 3, 2370, 55, 2425),
    ( 4, 2150, 55, 2205),
    ( 5, 1960, 55, 2015),
    ( 6, 2120, 55, 2175),
    ( 7, 2310, 55, 2365),
    ( 8, 2470, 55, 2525),
    ( 9, 2700, 55, 2755),
    (10, 2700, 55, 2755),
    (11, 2700, 55, 2755),
    (12, 2700, 55, 2755),
    (13, 2450, 55, 2505),
    (14, 2250, 55, 2305),
    (15, 2010, 55, 2065),
    (16, 1870, 55, 1925),
    (17, 2200, 55, 2255),
    (18, 2480, 55, 2535),
    (19, 1400, 55, 1455),
    (20, 1420, 55, 1475),
]

STOCK = {           # bar length (mm) → price (£)
    3000: 53.70,
    4000: 70.00,
    5000: 87.50,
    6000: 108.50,
}

# 0-based array of required cut lengths
required = [row[3] for row in PIECE_DATA]
n        = len(required)

# ── Pattern Generation ────────────────────────────────────────────────────────

def gen_patterns(required, bar_len):
    """Return every subset of piece indices whose total length ≤ bar_len."""
    min_len    = min(required)
    max_pieces = min(n, bar_len // min_len)   # theoretical upper bound per bar
    result     = []
    for r in range(1, int(max_pieces) + 1):
        for combo in combinations(range(n), r):
            if sum(required[i] for i in combo) <= bar_len:
                result.append(combo)
    return result

# Build master pattern list: (piece_indices_tuple, bar_size, price)
patterns = []
for size in sorted(STOCK):
    for pat in gen_patterns(required, size):
        patterns.append((pat, size, STOCK[size]))

print(f"Feasible patterns generated : {len(patterns):,}  "
      f"({n} pieces × {len(STOCK)} bar sizes)")

# ── ILP Formulation ───────────────────────────────────────────────────────────
#
#   Variables : x_i ∈ {0,1}  — use pattern i?
#   Minimise  : Σ price_i · x_i          (total bar cost)
#   Subject to: Σ x_i = 1  for each piece j    (every piece cut exactly once)

prob = pulp.LpProblem("cutting_stock_min_cost", pulp.LpMinimize)
x    = [pulp.LpVariable(f"x{i}", cat="Binary") for i in range(len(patterns))]

# Objective
prob += pulp.lpSum(patterns[i][2] * x[i] for i in range(len(patterns)))

# Coverage constraints
for j in range(n):
    prob += (
        pulp.lpSum(x[i] for i, (pat, _, __) in enumerate(patterns) if j in pat) == 1,
        f"piece_{j}"
    )

solver = pulp.PULP_CBC_CMD(msg=0)
prob.solve(solver)

print(f"Solver status              : {pulp.LpStatus[prob.status]}\n")

# ── Collect Results ───────────────────────────────────────────────────────────

selected = [
    (pat, size, price)
    for i, (pat, size, price) in enumerate(patterns)
    if pulp.value(x[i]) > 0.5
]
selected.sort(key=lambda t: (t[1], t[0][0]))

total_cost     = 0.0
total_waste    = 0
total_mat      = 0
bar_type_count = defaultdict(int)
rows           = []

for bar_num, (pat, size, price) in enumerate(selected, 1):
    used  = sum(required[j] for j in pat)
    waste = size - used
    total_cost    += price
    total_waste   += waste
    total_mat     += size
    bar_type_count[size] += 1

    # One row per piece in this bar
    for idx, j in enumerate(pat):
        rows.append({
            "Bar":          bar_num if idx == 0 else "",
            "Stock (mm)":   size    if idx == 0 else "",
            "Price (£)":    f"{price:.2f}" if idx == 0 else "",
            "Piece No":     PIECE_DATA[j][0],
            "Length (mm)":  PIECE_DATA[j][1],
            "Overhang (mm)":PIECE_DATA[j][2],
            "Cut (mm)":     required[j],
            "Used (mm)":    used    if idx == 0 else "",
            "Waste (mm)":   waste   if idx == 0 else "",
        })
    # Blank separator row between bars
    rows.append({k: "" for k in rows[0]})

# ── TSV Output (paste directly into Excel) ───────────────────────────────────

T = "\t"  # tab separator — Excel splits on paste

headers = ["Bar", "Stock (mm)", "Price (£)", "Piece No",
           "Length (mm)", "Overhang (mm)", "Cut (mm)", "Used (mm)", "Waste (mm)"]

print("\n" + "─" * 60)
print("COPY BELOW THIS LINE AND PASTE INTO EXCEL (Ctrl+V)")
print("─" * 60)

print(T.join(headers))
for row in rows:
    print(T.join(str(row[h]) for h in headers))

# Summary block (paste below the main table)
print()
print(T.join(["SUMMARY", ""]))
print(T.join(["Bar type", "Qty", "Unit price (£)", "Subtotal (£)"]))
for size in sorted(bar_type_count):
    qty  = bar_type_count[size]
    unit = STOCK[size]
    print(T.join([f"{size}mm", str(qty), f"{unit:.2f}", f"{qty*unit:.2f}"]))

print()
print(T.join(["Total bars",              str(len(selected))]))
print(T.join(["Total cost (£)",          f"{total_cost:.2f}"]))
print(T.join(["Material purchased (mm)", str(total_mat)]))
print(T.join(["Material required (mm)",  str(sum(required))]))
print(T.join(["Waste (mm)",              str(total_waste)]))
print(T.join(["Efficiency (%)",          f"{100*sum(required)/total_mat:.1f}"]))

print("─" * 60)
print("COPY ABOVE THIS LINE")