# Where is the store losing money, and what should it fix first?

A decision dashboard built with SQL (BigQuery, DuckDB) and Streamlit. Two datasets, two businesses, kept separate.

## Findings: Olist (Brazil marketplace)
| Question | Answer |
|---|---|
| Biggest leak | R$352k of paid orders (3.1% of order value) not delivered, Jul 2017 - Jun 2018 |
| Fix first | Chase stalled orders (R$214k); 25% recovery is about R$53k a year |
| Do customers return? | 2.2% ever order again on a later day |
| Is lateness why? | Barely: 1.36% vs 1.85% repeat within 180 days (correlation, 36 late repeaters) |
| What lateness does hurt | 7% of deliveries produce 32% of 1-2 star reviews |

## Findings: Google Merchandise Store (GA4, Nov 2020 - Jan 2021)
360,129 sessions, US$338k revenue.

| Question | Answer |
|---|---|
| Fix first | Checkout: only 44% of checkout sessions buy; 39% never reach payment details |
| Worth | +2 points of checkout completion is about US$15.5k over 3 months |
| Who drops off | New visitors complete 30% of checkouts, returning visitors 60% |
| What is not the problem | Device: desktop, mobile and tablet are within 2 points at checkout |
| Data caveat | 46% of checkout sessions have no add-to-cart event in the same session |

**Live dashboard:** https://funnel-retention-nwqrasdgennhmsmz6lxom4.streamlit.app/

## Run it
```
pip install -r requirements.txt
streamlit run app.py
```
1. **Olist:** aggregated tables are included. To rebuild, download
   [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce),
   unzip into `data/raw/olist/`, run `python src/build_olist.py`.
2. **GA4:** the extract is in `data/ga4/funnel.csv`. To refresh it, open the [BigQuery console](https://console.cloud.google.com/bigquery) (free sandbox), run
   `sql/ga4/01_extract.sql`, save results as CSV to `data/ga4/funnel.csv`, restart the app.

Tests: `python -m pytest -q`

## Method choices
* Repeat buying is measured only after the first order is delivered, over a fixed 180-day window.
* Money figures for undelivered orders are value at risk; the data has no refunds.
* Fixes are ranked on an equal 5% relative lift divided by effort. Ranked on +2 points each, the
  session-to-product-view step would come first.
* Effort scores and the recovery rate are assumptions, adjustable or labelled in the app.
* GA4 traffic medium is the one that first acquired the user, not the medium of each session.

## Data note
The committed Olist tables are built from the Kaggle release (99,441 orders, 99,224 reviews).

Olist data is licensed CC BY-NC-SA 4.0 (non-commercial, with attribution).
