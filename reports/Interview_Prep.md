# Zippto Night Owl — AI Walkthrough & Interview Preparation (32 Project-Specific Q&As)

**Participant:** Kota Sai Teja  
**Project:** Zippto Night Owl — Late-Night Delivery Profitability & Free-Delivery Experiment  

---

### 1. Why was DuckDB selected alongside Pandas?
DuckDB is an in-process OLAP SQL engine that queries Parquet files directly with zero server setup, supports window functions (`RANK() OVER`), CTEs, `generate_series` for calendar cross-joins, and `read_only=True` connections for safe AI-analyst SQL execution. Pandas handles complex timestamp/regex cleaning and SciPy/Statsmodels/bootstrap statistics, while DuckDB provides reproducible SQL answers for all 12 business questions and powers independent SQL-vs-Pandas cross-checks.

### 2. How were duplicate rows detected in `orders.csv`?
Raw `orders_raw.duplicated()` found **1,133** exact row duplicates. However, grouping by `order_id` revealed **3,702** duplicate rows (**3,477** DELIVERED, **123** REFUNDED, **102** CANCELLED). Inspecting the non-exact pairs showed they were identical orders ingested across both `app` (IST) and `legacy_pos` (UTC) or with city spelling aliases (`Bombay` vs `Mumbai`). After normalizing timestamps to IST and cities to canonical names, all 3,702 duplicates had **0 conflicting business attributes**.

### 3. Why were refund rows preserved instead of deleted as duplicates?
Refund rows represent legitimate negative financial transactions (`status = 'REFUNDED'`, `gmv < 0`, totaling **₹3,374,553.45** across **10,005** non-test deduplicated rows). In this dataset, refund `order_id`s carry a `-R` suffix (e.g., `O0306630-R`), so we strip `-R` to create `orig_order_id`, move them to a dedicated `refunds` table, deduplicate exact duplicate `-R` rows (123 removed), and aggregate by `orig_order_id` before joining to `cleaned_orders` so no many-to-many join duplication occurs.

### 4. How were UTC timestamps identified and converted to IST?
Every row from `source_system == 'legacy_pos'` (and ending with `'Z'`) is in UTC — **102,224** raw rows (Q11). In `normalize_timestamps_to_ist()`, we parse those rows with `pd.to_datetime(..., utc=True)`, convert via `.dt.tz_convert('Asia/Kolkata').dt.tz_localize(None)`, and parse `app` rows directly as IST without shifting, while preserving `created_at_raw`.

### 5. Why does IST normalization matter for this business problem?
UTC is 5 hours 30 minutes behind IST (`UTC+05:30`). Without converting `legacy_pos` UTC timestamps to IST:
- Night hours (`00:00–04:00 IST`) would be misclassified as `18:30–22:30 UTC` (daytime), corrupting night order counts, rider hourly costs (`₹58` at night vs `₹34–42` in day), and the `28 Sep 2026 00:00 IST` launch boundary.
- Cross-system duplicates (`app` IST vs `legacy_pos` UTC) would not match on timestamp.

### 6. How was City Normalization performed?
Using canonical city names from `stores.csv`, `customers.csv`, and `riders.csv` (`Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad`), `CITY_MAPPING` in `src/data_cleaning.py` mapped 9 non-canonical variants (`Bombay`, `mumbai`, `bengaluru `, `Bangalore`, `BLR`, `Gurgaon`, `gurugram`, `hyderabad `, `Hyd`), normalizing **102,359** raw rows with **0** city mismatches against dimension tables.

### 7. How were test orders and cancelled orders handled?
`is_test == True` flagged **917** raw rows (**900** after dedup), which also accounted for all **917** missing `customer_id` foreign keys. They were excluded before analysis. `CANCELLED` rows (**8,661** non-test deduplicated) were separated into `cancelled_orders.parquet` so only **316,981** `DELIVERED` orders enter GMV and unit economics.

### 8. How are Gross GMV, Net GMV, and Refund Rate defined?
- **Gross GMV**: Sum of `gmv` across cleaned `DELIVERED` orders (**₹179,631,206.20** over 16 weeks).
- **Net GMV**: `Gross GMV − positive refund_amount` (**₹176,256,652.75** over 16 weeks).
- **Refund Rate**: `(Total Refunded GMV / Gross GMV) × 100` — **2.72%** at night vs **1.81%** during the day post-launch.

### 9. How is Contribution Margin calculated in `src/unit_economics.py`?
Per `cost_sheet.json` and `cost_rider_by_hour.csv`:
- `Net Revenue = 0.22 × (GMV − discount) + delivery_fee`
- `Variable Contribution = Net Revenue − rider_cost_by_hour − ₹7 packaging`
- `Total Night Contribution = Sum(Variable Contribution) − Total Night Store Operating Cost`
Post-launch, Night has **+₹48.71/order** variable contribution, **-₹70.23/order** store fixed cost, and **₹-21.52/order** net contribution margin (**₹-631,513.43** total). Day has **+₹97.17/order** (**+₹14,030,313.76** total).

### 10. Why do zero-order store-nights matter, and how did we model them?
A dark store kept open from 00:00–04:00 IST incurs **₹2,300/night** regardless of whether any orders arrive. An `INNER JOIN` on orders would silently drop zero-order store-nights and understate fixed costs. We built `store_night_calendar` (56 post-launch nights × 16 night-enabled stores = **896 store-nights**, **₹2,060,800** total) and `LEFT JOIN`ed order counts into `store_night_ledger`. All 896 store-nights had ≥1 order (`zero_order_store_nights = 0`), and `allocated (₹2,060,800) + unallocated (₹0) = ₹2,060,800`.

### 11. What is the refund-adjusted sensitivity analysis?
Because `cost_sheet.json` does not explicitly specify whether refunded GMV reduces the 22% goods margin, we follow the official formula as primary (**₹-21.52/order** night) and report a refund-adjusted sensitivity (`Net Revenue − 0.22 × refund_amount`), which yields **₹-24.36/order** night (**₹-714,893.05** total) and **₹+94.88/order** day.

### 12. Which city is most unprofitable at night and why?
**Hyderabad** is most unprofitable per night order at **₹-52.14/order** (**₹-263,896.17** total, 22.59 orders/store-night vs 47 breakeven), closely followed by **Gurugram** at **₹-50.65/order** (**₹-265,379.95** total, 23.39 vs 49 breakeven). Together they drive **83.8%** of total night losses. **Bengaluru** (**₹-1.77/order**, 44.96 vs 47 breakeven) and **Mumbai** (**₹-9.41/order**, 40.06 vs 48 breakeven) are near breakeven.

### 13. Why do assigned users form the experiment denominator (Intent-to-Treat)?
In `experiment_assignment.csv`, **42,000** customers were randomized (`21,098` `free_delivery`, `20,902` `control`). Using only active/converted night buyers as the denominator introduces post-treatment selection bias. ITT includes all 42,000 assigned users (including 0-order users), preserving randomization balance.

### 14. How was randomization validated?
- **SRM Check**: Chi-square goodness-of-fit vs 50:50 gave `χ² = 0.9147, p = 0.3389` (no sample-ratio mismatch).
- **Covariate Balance**: City distribution (`p = 0.4925`), pre-launch orders (`SMD = -0.0021, p = 0.8257`), and pre-launch GMV (`SMD = -0.0061, p = 0.5337`) are tightly balanced; signup date has negligible `SMD = 0.0255`.

### 15. Why was customer-level bootstrap used instead of order-level t-tests?
A single customer can place multiple orders, violating the independence assumption of order-level tests. Aggregating to the **42,000 customer rows** and running a fixed-seed (`seed=42`, `n=2,000`) customer-level bootstrap + Welch's t-test respects customer-level clustering.

### 16. What were the exact experiment results and confidence intervals?
- **Night Conversion Rate**: `21.53%` vs `21.18%` (`+1.67%` rel lift, 95% CI `[-0.43, +1.14]` pp, `p = 0.377` -> **not significant**).
- **Night Orders / Assigned User**: `0.7467` vs `0.6501` (`+14.85%` lift, 95% CI `[+0.067, +0.126]`, `p = 1.66e-10` -> **significant**).
- **Variable Contribution / Assigned User**: `₹27.82` vs `₹40.30` (`-30.96%`, 95% CI `[₹-14.17, ₹-10.77]`, `p = 5.50e-48` -> **significant loss**).

### 17. Could the experiment result be wrong or biased?
Randomization is clean (`p=0.339` SRM, balanced pre-launch metrics), so internal validity is high. However, external validity is limited to an 8-week horizon, and store-night fixed costs are shared across both groups at the store level (which is why we report variable contribution per assigned user separately).

### 18. How was the novelty effect measured?
We tracked weekly ITT night orders/user across post-launch Weeks 1–8. Treatment lift decayed monotonically from **+36.52%** (Week 1) and **+27.12%** (Week 2) down to **+10.24%** (Week 5), **+7.45%** (Week 7), and **-0.12%** (Week 8) — proving the volume lift was a temporary novelty spike.

### 19. Does night delivery build daytime habits (Bonus 1)?
No. Observationally, night users had `3.45` pre-launch and `3.44` post-launch day orders/user (vs `3.40` and `3.44` for non-night users). Stratifying by pre-launch activity tiers (`0`, `1–2`, `3–5`, `6+`) showed identical daytime trajectories, and the randomized experiment showed no significant daytime lift (`3.4539` vs `3.4213`, `p = 0.275`).

### 20. Why was the Seasonal Naive (7-day) forecasting model selected (Bonus 2)?
Using a time-based 14-day holdout split (never random split), we compared Seasonal Naive (7-day), Day-of-Week Mean, and Ridge Regression (Trend + DOW). Seasonal Naive achieved the lowest holdout error (**MAE = 17.21**, **RMSE = 23.97**, **WAPE = 3.39%**). With only 56 daily observations, simpler weekly lag structure avoids overfitting.

### 21. How do dashboard filters work without distorting official answers?
In `src/dashboard_utils.py`, `render_global_filters()` filters `order_unit_economics` dynamically in memory and matches filtered post-launch night `(order_date, store_id)` pairs to `store_night_ledger`. Official full-period answers (M2/M3/M4) are clearly badged separately so users never confuse a filtered slice with an official KPI.

### 22. How does the AI Data Analyst ensure query safety (Bonus 3)?
`src/ai_analyst.py` uses `duckdb.connect(..., read_only=True)`, `validate_sql()` blocks all non-`SELECT`/`WITH` statements, multi-statement `;`, and destructive/file-access keywords (`DROP`, `DELETE`, `READ_CSV`, etc.), `execute_safe_sql()` enforces `LIMIT 100` and rejects any result containing `customer_id`/`rider_id`, and a deterministic NL-to-SQL router works offline without any paid API.

### 23. Where did AI help, and where was AI wrong?
AI accelerated pipeline, SQL, ReportLab, and Streamlit scaffolding. Genuine corrections logged in `reports/AI_Judgment.md` include: (1) correcting a pre-execution Q5 interpretation that assumed day SLA > night SLA when actual SQL proved night SLA (80.31%) > day SLA (66.58%); (2) discovering the `-R` refund `order_id` suffix before coding; and (3) fixing `validate_sql()` so CTEs grouping by `customer_id` are allowed while PII output columns remain blocked.

### 24. What business decision is recommended to the CFO?
**Modify & Restrict Night Owl:** (1) Discontinue the free-delivery experiment immediately; (2) Pause/exit Night Owl in Gurugram & Hyderabad (83.8% of losses); (3) Continue Bengaluru & Mumbai conditionally with a ₹25 delivery fee (or ₹500+ free-delivery threshold) and a 20% store-night cost reduction to lower breakeven from 48 to 38 orders/store-night.

### 25–32. Key Code & SQL Walkthrough Explanations
- **Q25 (`normalize_timestamps_to_ist`)**: Checks `source_system == 'legacy_pos'` or trailing `'Z'`, parses UTC with `utc=True`, converts to `Asia/Kolkata`, strips tzinfo so all timestamps are uniform naive IST.
- **Q26 (`store_night_calendar` SQL)**: Uses DuckDB `generate_series(DATE '2026-09-28', DATE '2026-11-22', INTERVAL 1 DAY)` cross-joined with `stores WHERE night_enabled = TRUE` to guarantee all 896 store-nights exist before left-joining orders.
- **Q27 (`refunds_agg`)**: Groups `refunds_linked` by `orig_order_id` (`SUM(refund_amount)`) before `LEFT JOIN`ing to `delivered_df` so a multi-refund order can never duplicate GMV.
- **Q28 (`_bootstrap_diff_ci`)**: Resamples customer-level arrays with replacement (`rng.integers`) in chunks of 250 for `n_boot=2000` with `seed=42` to compute 2.5th/97.5th percentile 95% CIs.
- **Q29 (`04_business_questions.sql` Q12)**: Computes `grp_users` from `experiment_assignment` (42,000) and `LEFT JOIN`s `grp_orders` so zero-order users stay in the denominator.
- **Q30 (`ensure_pipeline_ready`)**: Cached with `@st.cache_resource` in Streamlit; automatically downloads raw data, runs cleaning, builds DuckDB, and computes summaries on first boot in Streamlit Community Cloud.
- **Q31 (`test_pipeline.py`)**: Verifies 9 automated assertions including boundary timestamps (`2026-09-27T18:30:00Z` -> `2026-09-28 00:00:00 IST`), all 4 financial reconciliations, SQL==Pandas consistency across Q1–Q12, bootstrap reproducibility, and SQL-injection/PII blocking.
- **Q32 (Lineage)**: Every number in `CFO_Memo.pdf`, `Zippto_Night_Owl_Report.pdf`, `Business_Answers.csv`, and the Streamlit dashboard is generated programmatically from `zippto.duckdb` and `data/processed/*.json` — zero hardcoded KPIs.
