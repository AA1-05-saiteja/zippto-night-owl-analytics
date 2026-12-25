# Zippto Night Owl Analytics — Are Late-Night Orders Making or Losing Money?

**India AI Open Round 2 (Data Analyst — Build)**  
**Participant:** Kota Sai Teja  

## 1. Business Objective
Zippto launched **Night Owl** (00:00–04:00 IST grocery delivery) on **28 September 2026** across four cities (Bengaluru, Mumbai, Gurugram, Hyderabad), alongside a 42,000-customer randomized **free-delivery experiment**. This project evaluates:
1. Whether Night Owl is profitable after variable and fixed store-night costs.
2. Which cities perform better or worse.
3. Whether free delivery drives sustainable customer acquisition or destroys margin.
4. Whether Zippto should continue, modify, or discontinue Night Owl.

## 2. Verified Key Findings
- **Night Delivery Is Losing Money:** Over the 8 post-launch weeks (29,343 night orders), variable contribution is **+₹48.71/order** (+₹14.29L), but **₹2,300/store-night** fixed costs across 896 store-nights (₹20.61L) result in a **net loss of ₹-6,31,513.43 (₹-21.52/order)** — compared to **+₹97.17/order** (+₹1.40 Cr) for daytime orders.
- **Losses Concentrate in Two Cities:** Gurugram (**₹-50.65/order**, -₹2.65L) and Hyderabad (**₹-52.14/order**, -₹2.64L) drive **83.8%** of total night losses (~23 orders/store-night vs 47–49 breakeven). Bengaluru (**₹-1.77/order**, 44.96 vs 47 breakeven) and Mumbai (**₹-9.41/order**, 40.06 vs 48 breakeven) are near breakeven.
- **Free Delivery Failed ROI & Decayed to Zero:** In the 42,000-user ITT experiment, conversion lift was **not significant** (+1.67%, p=0.377), variable contribution per assigned user fell **-30.96%** (₹27.82 vs ₹40.30, p<0.001), and weekly order lift decayed from **+36.52% (Week 1)** to **-0.12% (Week 8)**.
- **CFO Recommendation:** **Modify & Restrict** — discontinue free delivery immediately, exit/pause Gurugram & Hyderabad night shifts, and optimize Bengaluru & Mumbai via fee restoration and store-cost reduction.

## 3. Technology Stack
Python 3.13, Pandas, NumPy, DuckDB, SQL, Streamlit, Plotly, SciPy, Statsmodels, Scikit-learn, PyArrow, ReportLab, Pytest.

## 4. Project Architecture
```text
zippto-night-owl-analytics/
├── app.py                     # Streamlit entrypoint
├── pages/                     # 10 multi-page dashboard views
├── src/                       # Modular ETL, SQL, stats, forecast, AI & PDF generators
├── sql/                       # Executed DuckDB SQL scripts (01..06)
├── reports/                   # CFO_Memo.pdf, Zippto_Night_Owl_Report.pdf, CSVs, AI_Judgment.md, Interview_Prep.md
├── notebooks/                 # zippto_analysis.ipynb
├── tests/                     # Automated pytest suite
└── data/                      # Raw (auto-downloaded) & processed Parquet/DuckDB
```

## 5. Reproducible Setup & Execution
Raw customer-level CSVs are excluded from version control and automatically downloaded from the official competition URL on first run:
```bash
pip install -r requirements.txt
python -m src.download_data
python -m src.data_cleaning
python -m src.database
python -m src.business_questions
python -m src.experiment_analysis
python -m src.customer_analysis
python -m src.forecasting
python -m src.report_generator
pytest -q
streamlit run app.py
```

## 6. Reports & Links
- **One-Page CFO Memo:** [reports/CFO_Memo.pdf](reports/CFO_Memo.pdf)
- **Full Analytical Report:** [reports/Zippto_Night_Owl_Report.pdf](reports/Zippto_Night_Owl_Report.pdf)
- **AI Judgment Log:** [reports/AI_Judgment.md](reports/AI_Judgment.md)
- **Interview Prep (32 Q&As):** [reports/Interview_Prep.md](reports/Interview_Prep.md)
