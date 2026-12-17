"""Analyse the retention-offer A/B test and decide who should get the offer.

Run from the repo root after pipeline.py:  python src/analyze.py
Prints the analysis, writes docs/results.csv and two charts to docs/images/.
"""
from pathlib import Path

import duckdb
import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from abstats import holm, sample_ratio_p_value, standardized_difference, two_proportion_test  # noqa: E402

DB = Path("data/lake/telecom.duckdb")

# Business assumptions, agreed with finance before looking at results.
CREDIT_PER_MONTH = 10.0   # offer: $10 off the bill for up to 3 months
GROSS_MARGIN = 0.50       # share of ARPU the carrier keeps
VALUE_MONTHS = 12         # a saved customer is valued at 12 months of margin
BASE = 100_000            # report rollout results per 100,000 eligible customers

SEGMENTS = [
    "Month-to-month, under 1 year",
    "Month-to-month, 1 year or more",
    "On contract",
]


def fmt_p(p):
    return "<0.001" if p < 0.001 else f"{p:.3f}"


def load():
    con = duckdb.connect(str(DB), read_only=True)
    df = con.execute("select * from gold.experiment_customers").fetchdf()
    df["churned_90d"] = df["churned_90d"].astype(int)
    return df


def check_design(df):
    print("1. Is the experiment trustworthy?")
    n = df.arm.value_counts()
    p = sample_ratio_p_value(n["control"], n["treatment"])
    print(f"   Split: control {n['control']:,}, treatment {n['treatment']:,}. "
          f"Sample ratio p = {p:.2f} ({'OK' if p > 0.001 else 'BROKEN: stop here'})")
    for col in ["monthly_arpu", "tenure_months", "avg_data_gb", "avg_support_calls"]:
        g = df.groupby("arm")[col].agg(["mean", "std"])
        d = standardized_difference(g.loc["control", "mean"], g.loc["treatment", "mean"],
                                    g.loc["control", "std"], g.loc["treatment", "std"])
        print(f"   {col:<18} control {g.loc['control', 'mean']:7.2f}  "
              f"treatment {g.loc['treatment', 'mean']:7.2f}  std diff {d:+.3f}"
              f"{'' if abs(d) < 0.1 else '  IMBALANCED'}")


def economics(group):
    """Net value per customer offered, in dollars, with a 95% interval."""
    c = group[group.arm == "control"]
    t = group[group.arm == "treatment"]
    r = two_proportion_test(c.churned_90d.sum(), len(c), t.churned_90d.sum(), len(t))
    customer_value = group.monthly_arpu.mean() * GROSS_MARGIN * VALUE_MONTHS
    cost = CREDIT_PER_MONTH * t.months_active.mean()   # credit is only paid while they stay
    saved = -r["diff"]                                  # churn points prevented
    r.update({
        "customers": len(group),
        "customer_value": customer_value,
        "offer_cost": cost,
        "net_per_customer": saved * customer_value - cost,
        "net_low": -r["ci_high"] * customer_value - cost,
        "net_high": -r["ci_low"] * customer_value - cost,
        "share_of_base": len(group),
    })
    return r


def main():
    df = load()
    check_design(df)

    print("\n2. Did the offer reduce churn?")
    overall = economics(df)
    print(f"   Churn: control {overall['rate_control']:.1%}, treatment {overall['rate_treatment']:.1%}, "
          f"difference {overall['diff']*100:+.1f} pts "
          f"(95% CI {overall['ci_low']*100:+.1f} to {overall['ci_high']*100:+.1f}), "
          f"p = {overall['p_value']:.1e}")

    print("\n3. Is it worth the money, and for whom?")
    rows = []
    for seg in SEGMENTS:
        r = economics(df[df.segment == seg])
        r["segment"] = seg
        rows.append(r)
    res = pd.DataFrame(rows)
    res["p_holm"] = holm(res.p_value.tolist())
    res["share_of_base"] = res.customers / res.customers.sum()

    for r in res.itertuples():
        print(f"   {r.segment:<31} churn {r.rate_control:5.1%} -> {r.rate_treatment:5.1%} "
              f"({r.diff*100:+5.1f} pts, adj. p {fmt_p(r.p_holm)})  "
              f"value saved ${-r.diff*r.customer_value:5.2f} - cost ${r.offer_cost:5.2f} "
              f"= net ${r.net_per_customer:+6.2f} per customer "
              f"(95% CI {r.net_low:+.2f} to {r.net_high:+.2f})")
    print(f"   {'Everyone':<31} net ${overall['net_per_customer']:+6.2f} per customer "
          f"(95% CI {overall['net_low']:+.2f} to {overall['net_high']:+.2f})")

    print(f"\n4. Rollout options, per {BASE:,} eligible customers")
    target = res[res.segment == SEGMENTS[0]].iloc[0]
    options = {
        "Offer to nobody": 0.0,
        "Offer to everyone": overall["net_per_customer"] * BASE,
        "Offer only to month-to-month, under 1 year":
            target.net_per_customer * target.share_of_base * BASE,
    }
    for name, value in options.items():
        print(f"   {name:<44} {value:+12,.0f} $")
    best = max(options, key=options.get)
    print(f"   Recommended: {best}")

    out = Path("docs/images")
    out.mkdir(parents=True, exist_ok=True)
    cols = ["segment", "customers", "rate_control", "rate_treatment", "diff", "ci_low", "ci_high",
            "p_value", "p_holm", "customer_value", "offer_cost", "net_per_customer", "net_low", "net_high"]
    res[cols].round(4).to_csv("docs/results.csv", index=False)
    plot(res, overall, out)


def plot(res, overall, out):
    labels = res.segment.tolist() + ["Everyone"]
    y = range(len(labels))[::-1]

    diff = res["diff"].tolist() + [overall["diff"]]
    lo = res.ci_low.tolist() + [overall["ci_low"]]
    hi = res.ci_high.tolist() + [overall["ci_high"]]
    fig, ax = plt.subplots(figsize=(8, 3.6))
    for yi, d, a, b in zip(y, diff, lo, hi):
        ax.plot([a * 100, b * 100], [yi, yi], color="#1f6feb", lw=2)
        ax.plot(d * 100, yi, "o", color="#1f6feb")
    ax.axvline(0, color="#555", lw=1)
    ax.set_yticks(list(y), labels)
    ax.set_xlabel("Change in 90-day churn, percentage points (95% CI)")
    ax.set_title("The offer cuts churn most for new month-to-month customers", loc="left")
    fig.tight_layout()
    fig.savefig(out / "churn_effect_by_segment.png", dpi=150)
    plt.close(fig)

    net = res.net_per_customer.tolist() + [overall["net_per_customer"]]
    nlo = res.net_low.tolist() + [overall["net_low"]]
    nhi = res.net_high.tolist() + [overall["net_high"]]
    fig, ax = plt.subplots(figsize=(8, 3.6))
    colors = ["#1f6feb" if v > 0 else "#d1242f" for v in net]
    ax.barh(list(y), net, color=colors)
    ax.errorbar(net, list(y), xerr=[[n - a for n, a in zip(net, nlo)], [b - n for n, b in zip(net, nhi)]],
                fmt="none", ecolor="#333", capsize=3)
    ax.axvline(0, color="#555", lw=1)
    ax.set_yticks(list(y), labels)
    ax.set_xlabel("Net value per customer offered, $ (95% CI)")
    ax.set_title("Only new month-to-month customers are worth the credit", loc="left")
    fig.tight_layout()
    fig.savefig(out / "net_value_by_segment.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main()
