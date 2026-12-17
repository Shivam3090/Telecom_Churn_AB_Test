# Telecom Retention Offer: Pipeline and A/B Test

**Portfolio case study, synthetic data.** A Canadian wireless carrier tested a $10/month bill credit (for up to 3 months) on 40,000 postpaid customers to reduce churn. The test "worked": churn fell from 13.4% to 10.2%. But giving the offer to everyone would **lose about $1.2M per 100,000 customers**. Targeting only new month-to-month customers **earns about $0.54M**.

**Stack:** Python · DuckDB (bronze / silver / gold layers) · SQL · SciPy · pytest · Matplotlib

![Net value by segment](docs/images/net_value_by_segment.png)

## The answer

| Customer group | Customers | Churn without → with offer | Change (95% CI) | Net value per customer offered |
|---|---|---|---|---|
| Month-to-month, under 1 year | 10,332 | 27.5% → 17.2% | −10.3 pts (−11.9 to −8.7) | **+$20.80** |
| Month-to-month, 1 year or more | 10,443 | 14.2% → 12.5% | −1.7 pts (−3.0 to −0.4) | −$20.42 |
| On contract | 19,065 | 5.4% → 5.1% | −0.3 pts (−0.9 to +0.4), not significant | −$27.67 |
| **Everyone** | 39,840 | 13.4% → 10.2% | −3.2 pts (−3.9 to −2.6) | **−$12.09** |

Each offer costs about $28 in credits. A saved customer is worth about $470 (12 months of margin), so the offer only pays when it prevents roughly 6 churns per 100 customers. Only new month-to-month customers clear that bar. Contract customers rarely leave anyway, so their credits mostly go to people who would have stayed.

**Recommendation:** offer the credit only to month-to-month customers in their first year. See the [decision memo](docs/decision_memo.md).

## How it works

```
src/generate.py      raw CRM, usage, experiment-log and billing extracts, with real-world problems
        ↓
sql/01_bronze.sql    land every file as received (text columns, source file, load time)
sql/02_silver.sql    type, deduplicate, standardize; untrusted rows go to silver.rejects with a reason
sql/03_gold.sql      one row per customer in the experiment, with segment and 90-day outcome
        ↓            src/pipeline.py runs the layers, then 9 quality gates; any failure stops the run
src/analyze.py       trust checks → overall effect → effect and value by segment → rollout decision
```

### Data quality gates

The pipeline stops if any gate fails, so bad data never reaches the analysis.

- One row per customer in silver and gold; one test group per customer
- Every province mapped to a postal code (the CRM spells Ontario three ways)
- No negative data-usage readings, no missing ARPU, every customer has usage history
- No cancellation dated before the customer joined the test
- **Reconciliation:** every customer in the raw experiment log ends up in gold or in the rejected table

Rejected: 90 customers logged in both test groups (contaminated), 70 who had already cancelled before the test, and 60 negative usage readings.

### Analysis checks before reading results

1. **Sample ratio:** 19,879 control vs 19,961 treatment; chi-square p = 0.68, so the 50/50 randomization held.
2. **Balance:** ARPU, tenure, data use and support calls are the same in both groups (all standardized differences under 0.01).
3. **Multiple testing:** segment p-values use the Holm correction, since three groups are tested.
4. **Business assumptions** ($10 credit, 50% margin, 12-month customer value) are fixed in code before results are read.

![Churn effect by segment](docs/images/churn_effect_by_segment.png)

## Run it

```bash
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

python src/generate.py            # data/raw/*.csv
python src/pipeline.py            # data/lake/telecom.duckdb, 9 quality gates
python -m pytest -q               # 6 tests for the statistics functions
python src/analyze.py             # results, docs/results.csv, charts
```

## How this maps to a production lakehouse

The bronze, silver and gold layers are the same medallion design used on Databricks. In production: the raw extracts land in cloud storage, each layer is a Delta table, the SQL runs as scheduled jobs (Airflow or Databricks Workflows), and the quality gates run as expectations that block the downstream tables. DuckDB keeps this repo runnable on a laptop in seconds.

## Limits

- The data is synthetic, and the generator contains the true effect by segment. The value here is the method.
- Segments were defined before the analysis. Searching many segments for a winner would need a fresh test to confirm it.
- 90 days is short. A longer window may show some saved customers leave once the credit ends, which would lower the value of every segment.
