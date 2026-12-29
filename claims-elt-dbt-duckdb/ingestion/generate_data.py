"""Generate synthetic insurance policy, claim and payment data.

All data is randomly generated. No real customer, policy or claim data is used.
A small, controlled share of records is made "dirty" on purpose (duplicates,
missing values, bad casing) so the downstream models have real cleaning to do.
"""

from __future__ import annotations

import argparse
import csv
import logging
import random
from datetime import date, timedelta
from pathlib import Path

log = logging.getLogger(__name__)

STATES = ["VA", "MD", "DC", "TX", "CA", "NY", "FL", "IL"]
LINES = ["AUTO", "HOME", "COMMERCIAL_PROPERTY", "GENERAL_LIABILITY"]
CLAIM_STATUSES = ["OPEN", "CLOSED", "DENIED", "REOPENED"]
CAUSES = ["COLLISION", "THEFT", "WATER_DAMAGE", "FIRE", "WIND_HAIL", "LIABILITY"]


def _rand_date(rng: random.Random, start: date, end: date) -> date:
    return start + timedelta(days=rng.randint(0, (end - start).days))


def generate(out_dir: Path, n_policies: int = 2000, seed: int = 42) -> dict[str, int]:
    """Write policies.csv, claims.csv and payments.csv to ``out_dir``.

    Returns the number of rows written per file.
    """
    rng = random.Random(seed)
    out_dir.mkdir(parents=True, exist_ok=True)

    policies, claims, payments = [], [], []
    for i in range(1, n_policies + 1):
        start = _rand_date(rng, date(2023, 1, 1), date(2025, 12, 31))
        policies.append(
            {
                "policy_id": f"P{i:06d}",
                "line_of_business": rng.choice(LINES),
                "state": rng.choice(STATES),
                "annual_premium": round(rng.uniform(400, 25000), 2),
                "effective_date": start.isoformat(),
                "expiration_date": (start + timedelta(days=365)).isoformat(),
                "updated_at": f"{start.isoformat()} 00:00:00",
            }
        )

    claim_no = 0
    for p in policies:
        for _ in range(rng.choices([0, 1, 2, 3], weights=[55, 30, 10, 5])[0]):
            claim_no += 1
            eff = date.fromisoformat(p["effective_date"])
            loss = _rand_date(rng, eff, eff + timedelta(days=364))
            reported = loss + timedelta(days=rng.randint(0, 45))
            status = rng.choice(CLAIM_STATUSES)
            claims.append(
                {
                    "claim_id": f"C{claim_no:07d}",
                    "policy_id": p["policy_id"],
                    "loss_date": loss.isoformat(),
                    "reported_date": reported.isoformat(),
                    "cause_of_loss": rng.choice(CAUSES),
                    "status": status,
                    "reserve_amount": round(rng.uniform(250, 6000), 2),
                }
            )
            for k in range(rng.randint(0, 3) if status != "DENIED" else 0):
                payments.append(
                    {
                        "payment_id": f"{claims[-1]['claim_id']}-{k + 1}",
                        "claim_id": claims[-1]["claim_id"],
                        "payment_date": (reported + timedelta(days=rng.randint(5, 120))).isoformat(),
                        "amount": round(rng.uniform(50, 2500), 2),
                    }
                )

    # Controlled data-quality issues the staging layer must handle.
    for row in rng.sample(claims, k=max(1, len(claims) // 50)):
        claims.append(dict(row))  # exact duplicates
    for row in rng.sample(claims, k=max(1, len(claims) // 40)):
        row["cause_of_loss"] = row["cause_of_loss"].lower()  # inconsistent casing
    for row in rng.sample(payments, k=max(1, len(payments) // 60)):
        row["amount"] = ""  # missing amounts

    counts = {}
    for name, rows in {"policies": policies, "claims": claims, "payments": payments}.items():
        path = out_dir / f"{name}.csv"
        with path.open("w", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        counts[name] = len(rows)
        log.info("wrote %s rows to %s", len(rows), path)
    return counts


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("data/raw"))
    parser.add_argument("--policies", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    generate(args.out, args.policies, args.seed)


if __name__ == "__main__":
    main()
