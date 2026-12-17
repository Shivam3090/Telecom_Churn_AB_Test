# Decision memo: who should get the retention credit

**To:** VP Customer Retention · **From:** Shivam Joshi, Analytics · **Data:** 90-day retention test, 39,840 postpaid customers (synthetic portfolio case study)

## Recommendation

Offer the $10/month credit **only to month-to-month customers in their first year**. Do not roll it out to everyone.

Per 100,000 eligible customers:

| Option | Net value |
|---|---|
| Offer to everyone | **−$1.21M** |
| Offer to nobody | $0 |
| Offer to month-to-month, under 1 year only | **+$0.54M** |

## Why

The test was clean: the 50/50 split held, and both groups looked the same before the offer.

The offer does reduce churn overall, from 13.4% to 10.2%. But it costs about $28 per customer, and a saved customer is worth about $470. So it only pays where it prevents about 6 churns per 100 customers offered.

- **Month-to-month, under 1 year:** churn falls from 27.5% to 17.2%, 10 churns prevented per 100. Net **+$20.80** per customer.
- **Month-to-month, 1 year or more:** churn falls from 14.2% to 12.5%, under 2 per 100. Net **−$20.42**.
- **On contract:** no meaningful change (5.4% to 5.1%, not significant). Net **−$27.67**. These customers were going to stay anyway.

## Risks

- **Short window.** Some saved customers may leave when the credit ends. Re-measure churn at 6 months before scaling up.
- **Segment drift.** The target group should be rebuilt monthly, since customers move out of it after their first year.
- **Gaming.** If customers learn that threatening to leave earns a credit, call-centre demand rises. Keep the offer proactive, not on request.

## Next steps

1. Launch to the target group with a 10% holdout, so we keep measuring the true effect.
2. Track churn, credit cost and net value monthly; review at 6 months.
3. Test a cheaper offer (for example $5 for 3 months) on the month-to-month, 1 year or more group, where the current credit is too expensive.
