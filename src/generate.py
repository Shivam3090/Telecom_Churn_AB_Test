"""Generate raw source files for a Canadian telecom retention test.

Scenario: on 2026-03-01 a wireless carrier randomly offered 40,000 postpaid
customers a $10/month bill credit for 3 months to stop them leaving.
Half got the offer (treatment), half did not (control). We then watch who
cancels in the next 90 days.

Writes four CSV files to data/raw/, the way they would land from source systems,
including the kinds of problems real extracts have:
  customers.csv      CRM extract: duplicates, inconsistent province names, missing ARPU
  usage.csv          6 months of usage before the test: some negative data readings
  assignments.csv    experiment platform log: duplicate rows, customers logged in both arms
  cancellations.csv  billing system: duplicate rows, cancellations from before the test
"""
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 7
N = 40_000
TEST_START = pd.Timestamp("2026-03-01")
WINDOW_DAYS = 90

# Province: share of customers and the spellings that appear in the CRM.
PROVINCES = {
    "ON": (0.39, ["ON", "Ontario", "ont"]),
    "QC": (0.22, ["QC", "Quebec", "Québec"]),
    "BC": (0.14, ["BC", "British Columbia"]),
    "AB": (0.12, ["AB", "Alberta"]),
    "MB": (0.04, ["MB", "Manitoba"]),
    "SK": (0.03, ["SK", "Saskatchewan"]),
    "NS": (0.03, ["NS", "Nova Scotia"]),
    "NB": (0.03, ["NB", "New Brunswick"]),
}

# Contract mix and 90-day churn without the offer, by contract and tenure.
CONTRACTS = {"Month-to-month": 0.52, "1-year": 0.26, "2-year": 0.22}


def base_churn(contract, tenure):
    if contract == "Month-to-month":
        return 0.27 if tenure < 12 else 0.15
    if contract == "1-year":
        return 0.065
    return 0.045


def offer_effect(contract, tenure):
    """Relative drop in churn when the offer is made. The true effect, unknown to analysts."""
    if contract == "Month-to-month":
        return 0.36 if tenure < 12 else 0.20
    return 0.06


def make_customers(rng):
    ids = [f"C{i:06d}" for i in range(1, N + 1)]
    codes = list(PROVINCES)
    prov = rng.choice(codes, size=N, p=[PROVINCES[c][0] for c in codes])
    contract = rng.choice(list(CONTRACTS), size=N, p=list(CONTRACTS.values()))
    tenure = np.where(
        contract == "Month-to-month",
        rng.gamma(1.6, 9, N),
        rng.gamma(3.0, 11, N),
    ).round().clip(1, 120).astype(int)
    arpu = rng.normal(np.where(contract == "Month-to-month", 78, 92), 18).clip(35, 190).round(2)
    signup = TEST_START - pd.to_timedelta(tenure * 30, unit="D")

    df = pd.DataFrame({
        "customer_id": ids,
        "signup_date": signup.strftime("%Y-%m-%d"),
        "province": [rng.choice(PROVINCES[p][1]) for p in prov],
        "contract": contract,
        "monthly_arpu": arpu,
        "_prov": prov,
        "_tenure": tenure,
    })
    return df


def make_usage(rng, cust):
    months = pd.date_range(TEST_START - pd.DateOffset(months=6), periods=6, freq="MS")
    rows = []
    risk = cust.apply(lambda r: base_churn(r.contract, r._tenure), axis=1).to_numpy()
    for m in months:
        data_gb = rng.gamma(2.2, 6, len(cust)).round(2)
        calls = rng.poisson(0.2 + 2.5 * risk)
        rows.append(pd.DataFrame({
            "customer_id": cust.customer_id,
            "month": m.strftime("%Y-%m-%d"),
            "data_gb": data_gb,
            "support_calls": calls,
        }))
    usage = pd.concat(rows, ignore_index=True)
    bad = rng.choice(len(usage), 60, replace=False)
    usage.loc[bad, "data_gb"] = -usage.loc[bad, "data_gb"]  # meter glitch
    return usage


def make_test(rng, cust):
    arm = np.where(rng.random(N) < 0.5, "treatment", "control")
    assigned = TEST_START + pd.to_timedelta(rng.integers(0, 3, N), unit="D")

    p0 = np.array([base_churn(c, t) for c, t in zip(cust.contract, cust._tenure)])
    lift = np.array([offer_effect(c, t) for c, t in zip(cust.contract, cust._tenure)])
    p = np.where(arm == "treatment", p0 * (1 - lift), p0)
    churned = rng.random(N) < p
    cancel_day = rng.integers(1, WINDOW_DAYS + 1, N)

    assignments = pd.DataFrame({
        "customer_id": cust.customer_id,
        "arm": arm,
        "assigned_at": assigned.strftime("%Y-%m-%d"),
    })
    cancels = pd.DataFrame({
        "customer_id": cust.customer_id[churned],
        "cancel_date": (assigned[churned] + pd.to_timedelta(cancel_day[churned], unit="D")).strftime("%Y-%m-%d"),
    })

    # Problems in the experiment log.
    dup = assignments.sample(150, random_state=1)
    both = assignments.sample(90, random_state=2).copy()
    both["arm"] = np.where(both.arm == "treatment", "control", "treatment")
    assignments = pd.concat([assignments, dup, both], ignore_index=True)

    # Problems in the billing extract.
    dup_c = cancels.sample(40, random_state=3)
    early = cust.sample(70, random_state=4)
    early_c = pd.DataFrame({
        "customer_id": early.customer_id,
        "cancel_date": (TEST_START - pd.to_timedelta(rng.integers(5, 60, 70), unit="D")).strftime("%Y-%m-%d"),
    })
    cancels = pd.concat([cancels, dup_c, early_c], ignore_index=True)
    return assignments.sample(frac=1, random_state=5), cancels.sample(frac=1, random_state=6)


def main():
    rng = np.random.default_rng(SEED)
    cust = make_customers(rng)
    usage = make_usage(rng, cust)
    assignments, cancels = make_test(rng, cust)

    # Problems in the CRM extract.
    customers = cust.drop(columns=["_prov", "_tenure"])
    customers.loc[customers.sample(120, random_state=8).index, "monthly_arpu"] = np.nan
    customers = pd.concat([customers, customers.sample(200, random_state=9)], ignore_index=True)

    out = Path("data/raw")
    out.mkdir(parents=True, exist_ok=True)
    Path("data/lake").mkdir(parents=True, exist_ok=True)
    customers.to_csv(out / "customers.csv", index=False)
    usage.to_csv(out / "usage.csv", index=False)
    assignments.to_csv(out / "assignments.csv", index=False)
    cancels.to_csv(out / "cancellations.csv", index=False)

    for name, df in [("customers", customers), ("usage", usage),
                     ("assignments", assignments), ("cancellations", cancels)]:
        print(f"{name:<14} {len(df):>8,} rows")


if __name__ == "__main__":
    main()
