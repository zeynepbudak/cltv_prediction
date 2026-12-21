# Customer Lifetime Value Prediction with BG-NBD and Gamma-Gamma

Predicting how much each customer of an omnichannel shoe retailer (FLO) will spend in the next six months, and grouping customers into value segments for sales and marketing planning.

## Business problem

FLO wants a medium- to long-term plan for its sales and marketing activities. To build it, the company needs to know the future value that each existing customer is likely to bring.

## Data

About 20,000 customers who made their last purchase in 2020–2021 and shopped both online and offline.

| Column | Description |
|---|---|
| `master_id` | Unique customer ID |
| `order_channel` | Channel used for shopping (Android, iOS, Desktop, Mobile, Offline) |
| `last_order_channel` | Channel of the most recent purchase |
| `first_order_date` / `last_order_date` | Dates of the first and the most recent purchase |
| `last_order_date_online` / `last_order_date_offline` | Most recent online / offline purchase date |
| `order_num_total_ever_online` / `_offline` | Total number of online / offline purchases |
| `customer_value_total_ever_online` / `_offline` | Total online / offline spend |
| `interested_in_categories_12` | Categories bought in the last 12 months |

> The dataset is private and is not included in this repository.

## Method

Customer lifetime value is predicted with two probabilistic models from the [lifetimes](https://github.com/CamDavidsonPilon/lifetimes) library:

| Model | What it predicts | Input |
|---|---|---|
| **BG-NBD** (Beta Geometric / Negative Binomial) | How many purchases a customer will make in a given period | Repeat purchases, recency, customer age |
| **Gamma-Gamma** | How much a customer will spend per purchase | Repeat purchases, average spend |

**6-month CLTV = expected number of purchases × expected average spend**, discounted by 1% per month.

Steps:

1. **Preparation:** cap extreme purchase counts and spend, combine online and offline totals, and convert date columns.
2. **Summary table** per customer, with the analysis date set two days after the last purchase in the data:
   - `frequency`: number of **repeat** purchases (total purchases − 1)
   - `recency_weekly`: weeks between the first and the last purchase
   - `T_weekly`: weeks between the first purchase and the analysis date
   - `monetary_avg`: average spend per purchase
3. **Model fitting:** BG-NBD and Gamma-Gamma. The script also checks the Gamma-Gamma assumption that purchase frequency and average spend are not correlated.
4. **Prediction:** expected purchases in 3 and 6 months, expected average spend and 6-month CLTV.
5. **Segmentation:** customers are split into four equal-sized groups by CLTV: **A** (highest) to **D** (lowest).

## Using the segments

Example actions for two of the segments:

- **Segment A (highest expected value):** keep these customers engaged with loyalty rewards, early access to new collections and personalised recommendations, rather than discounts.
- **Segment B:** these customers are valuable, but they are expected to buy less than segment A. Cross-category offers (for example, sportswear for shoe buyers) can raise their purchase frequency and move them into segment A.

## How to run

```bash
pip install -r requirements.txt
python cltv_prediction.py --data data/flo_data_20K.csv
```

The script prints the top customers and a summary per segment, and saves all predictions to the `output/` folder.

> **Note:** the `lifetimes` library is no longer actively developed. Its models are now maintained in [PyMC-Marketing](https://www.pymc-marketing.io/). The code here works with lifetimes 0.11.

## Tech stack

Python, pandas, lifetimes
