"""Generate synthetic order events as JSON lines.

The data is random and contains deliberate problems: duplicate events,
late-arriving updates, malformed JSON lines, negative quantities and a field
added part-way through the stream (schema drift).
"""

from __future__ import annotations

import json
import random
from datetime import datetime, timedelta
from pathlib import Path

CATEGORIES = ["electronics", "home", "grocery", "apparel", "toys"]
STATUSES = ["CREATED", "PAID", "SHIPPED", "DELIVERED", "CANCELLED"]


def generate(out_file: Path, n_orders: int = 500, seed: int = 11) -> int:
    rng = random.Random(seed)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    start = datetime(2026, 1, 1)
    lines: list[str] = []
    event_no = 0
    for i in range(1, n_orders + 1):
        ts = start + timedelta(minutes=rng.randint(0, 60 * 24 * 60))
        base = {
            "order_id": f"O{i:06d}",
            "customer_id": f"CU{rng.randint(1, 150):04d}",
            "category": rng.choice(CATEGORIES),
            "unit_price": round(rng.uniform(2, 400), 2),
            "quantity": rng.randint(1, 5),
        }
        for status in STATUSES[: rng.randint(1, 4)] if rng.random() > 0.05 else ["CREATED", "CANCELLED"]:
            event_no += 1
            ts += timedelta(hours=rng.randint(1, 48))
            ev = {**base, "event_id": f"E{event_no:08d}", "status": status, "event_ts": ts.isoformat()}
            if i > n_orders * 0.7:  # schema drift: a new optional field appears
                ev["channel"] = rng.choice(["web", "mobile", "store"])
            lines.append(json.dumps(ev))

    for line in rng.sample(lines, k=len(lines) // 40):  # exact duplicates
        lines.append(line)
    for _ in range(max(1, n_orders // 100)):  # malformed lines
        lines.append('{"order_id": "BROKEN", "quantity": ')
    for idx in rng.sample(range(len(lines)), k=max(1, len(lines) // 80)):  # bad quantities
        try:
            ev = json.loads(lines[idx])
        except json.JSONDecodeError:
            continue
        ev["quantity"] = -1
        lines[idx] = json.dumps(ev)

    rng.shuffle(lines)  # events arrive out of order
    out_file.write_text("\n".join(lines) + "\n")
    return len(lines)
