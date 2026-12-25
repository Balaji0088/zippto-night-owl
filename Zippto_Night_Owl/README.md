# 🦉 Zippto Night Owl — Are Late-Night Orders Making or Losing Money?

> **Verdict:** *Fix nights surgically — don't shut them down, end free delivery.*  
> Headline nights burn **−₹6.32L in 8 weeks (−₹41.05L/yr)**, but **Bengaluru (+₹10.58/ord)** and **Mumbai (+₹4.31/ord)** are **already profitable at the ₹25 delivery fee**. Free delivery bought a textbook novelty spike (**+36.6% in W9 → −0.03% in W16**; n = 8 weekly observations), while Gurugram & Hyderabad drive **83.8% of losses** due to low store density (~23 orders/store-night vs 37.1 breakeven). **Target swing: +₹54.37L/year (−₹41.05L → +₹13.32L/yr).**

---

## 🔗 Deliverables & Repository Links

- **GitHub Repository:** https://github.com/Balaji0088/zippto-night-owl
- **1-Page CFO Memo (M6):** [`reports/CFO_Memo_1Page.pdf`](reports/CFO_Memo_1Page.pdf) · [`reports/CFO_Memo_1Page.md`](reports/CFO_Memo_1Page.md)
- **Full Analytical Report (M1–M7):** [`reports/Zippto_Night_Owl_Full_Report.pdf`](reports/Zippto_Night_Owl_Full_Report.pdf)
- **Reproducible DuckDB SQL:**
  - [`sql/01_clean_pipeline.sql`](sql/01_clean_pipeline.sql) (M1 cleaning, UTC→IST via raw markers, dedup, `-R` refunds, 896 store-night spine)
  - [`sql/02_unit_economics.sql`](sql/02_unit_economics.sql) (M2 contribution margin waterfall by hour band, city, experiment group & 16 night stores)
  - [`sql/03_12_questions.sql`](sql/03_12_questions.sql) (M3 exact queries for Q1–Q12)
  - [`sql/04_experiment_readout.sql`](sql/04_experiment_readout.sql) (M4 experiment user mart, novelty trend & cohort retention)
- **Analysis Notebook:** [`notebooks/zippto_night_owl_analysis.ipynb`](notebooks/zippto_night_owl_analysis.ipynb)
- **Dashboard App:** [`app.py`](app.py) (Streamlit — ready for Streamlit Community Cloud)

---

## 📊 Verified Answers to All 12 Business Questions (Q1–Q12)

| # | Question | Verified Answer | SQL Reference |
| :- | :--- | :--- | :--- |
| Q1 | Delivered orders after cleaning (all 16 weeks) | **316,981** | `sql/03_12_questions.sql` (Q1) |
| Q2 | Net GMV by city since launch (ranked) | **#1 Bengaluru** ₹3.21 Cr · **#2 Mumbai** ₹2.92 Cr · **#3 Gurugram** ₹1.70 Cr · **#4 Hyderabad** ₹1.68 Cr | `sql/03_12_questions.sql` (Q2) |
| Q3 | Share of orders since launch that are night | **16.89%** (29,343 / 173,726) | `sql/03_12_questions.sql` (Q3) |
| Q4 | AOV (GMV) — Night vs Day | **Night ₹475.08** \| **Day ₹575.30** | `sql/03_12_questions.sql` (Q4) |
| Q5 | On-time % — Night vs Day | **Night 80.31%** \| **Day 66.58%** | `sql/03_12_questions.sql` (Q5) |
| Q6 | Contribution margin / order (incl. 896 store-nights = ₹20,60,800) | **Night −₹21.52** \| **Day +₹97.17** | `sql/03_12_questions.sql` (Q6) |
| Q7 | City with most negative CM per night order | **Hyderabad (−₹52.14/ord; −₹2.64L)** *(Gurugram: −₹50.65/ord)* | `sql/03_12_questions.sql` (Q7) |
| Q8 | Night repeat rate (≥2 night orders) | **85.72%** (7,687 / 8,968 customers) | `sql/03_12_questions.sql` (Q8) |
| Q9 | Refund rate (refunded GMV % of GMV) | **Night 2.72%** \| **Day 1.81%** | `sql/03_12_questions.sql` (Q9) |
| Q10 | Duplicate order rows removed | **3,702 raw** (3,685 non-test + 17 test; *exact-row dedup catches only 1,133*) | `sql/03_12_questions.sql` (Q10) |
| Q11 | Raw rows stamped in UTC | **102,224** (identified via raw `'Z'`/`+00:00`/`UTC`/`GMT` markers; 0 discrepancy vs `legacy_pos`) | `sql/03_12_questions.sql` (Q11) |
| Q12 | Experiment night orders/user & % lift | **Free 0.7467** vs **Control 0.6501** → **+14.86% lift** (95% CI `[+10.30%, +19.41%]`, `p < 1e-9`) | `sql/03_12_questions.sql` (Q12) |

---

## ✨ Key Features & Engineering Highlights

1. **Option A Executive Header + One-Click `Ask AI` Shortcut:** Reclaims Streamlit's top margin, displays live data/SRM status pills and Target Annual Swing (`+₹54.4L`), and jumps directly to the **Gen AI SQL Copilot (M7)**.
2. **Live "Trap Toggle" (M1 Demo):** Flip off the UTC→IST fix or ₹2,300/store-night fixed cost in the sidebar to watch **12,071 misclassified post-launch orders** distort night profitability in real time.
3. **Hardened Gen AI SQL Copilot + Strict Guardrail (M7):**
   - Works **offline with zero API key** (deterministic Verified Local SQL Engine) or live with an OpenAI API key.
   - Enforces a **single read-only `SELECT`/`WITH` statement**, blocks all DDL/DML/config/external-IO keywords & functions, checks Zippto data traps (`hour_raw`, missing fixed store cost, `raw_orders`), **completely blocks execution on any `FAIL`**, and runs inside a sandboxed DuckDB session with `SET enable_external_access = false;`.
4. **Interactive CFO Policy Simulator:** Stress-tests night delivery fee (₹0–₹49), demand elasticity, per-city store count (1–4), consolidation retention %, `NIGHT15` funding share (22% vs 100%), and MOV/basket lift.
5. **Rigorous Experiment Readout (M4):** SRM (`p = 0.3389`), city-level randomization balance, pre-launch placebo (`p = 0.826`), honest CUPED check (`r = 0.0082`, 0.01% variance reduction), **ITT (causal) separated from conditional/descriptive metrics**, bootstrap + Welch CIs, weekly novelty decay (`−4.26 pp/wk`, `p = 0.0022`, explicitly noting `n = 8` weekly observations), and cohort retention.

---

## 🏗️ Project Architecture

```text
zippto-night-owl/
├── app.py                              # 7-tab Streamlit executive dashboard
├── requirements.txt                    # Python dependencies
├── .streamlit/config.toml              # Dark-navy & amber Night Owl theme
├── .gitignore                          # Ignores __pycache__, raw CSVs & 66MB DuckDB file
├── sql/                                # DuckDB SQL (M1–M4)
│   ├── 01_clean_pipeline.sql           # UTC marker parsing, dedup, -R refunds, 896 spine
│   ├── 02_unit_economics.sql           # Hour-band, city, experiment & store CM queries
│   ├── 03_12_questions.sql             # Exact reproducible queries for Q1–Q12
│   └── 04_experiment_readout.sql       # User-level mart, novelty decay, cohort retention
├── src/
│   ├── etl.py                          # Auto-download + DuckDB ETL + assertions + SciPy stats
│   ├── ai_copilot.py                   # Offline/live SQL Copilot + strict sandboxed guardrail
│   ├── generate_charts.py              # 6 high-res Matplotlib figures (reports/charts/)
│   └── generate_reports.py             # DejaVuSans Unicode PDFs (CFO Memo + Full Report)
├── notebooks/
│   └── zippto_night_owl_analysis.ipynb # End-to-end reproducible analysis notebook
├── data/mart/                          # Compact Parquet marts + results_summary.json (~10 MB)
└── reports/
    ├── CFO_Memo_1Page.pdf              # Strictly 1-page board brief (M6)
    ├── CFO_Memo_1Page.md
    ├── Zippto_Night_Owl_Full_Report.pdf
    └── charts/                         # 6 PNG figures
```

**Technologies Used:** Python 3.13 · DuckDB · Pandas · NumPy · SciPy · Statsmodels · Plotly · Matplotlib · ReportLab · Streamlit · OpenAI API *(optional)*.

---

## 🚀 Setup & Run Locally

```bash
git clone https://github.com/Balaji0088/zippto-night-owl.git
cd zippto-night-owl
pip install -r requirements.txt

# Launch dashboard immediately using the included compact Parquet marts
streamlit run app.py

# (Optional) Rebuild marts from scratch (auto-downloads raw Zippto zip if missing)
python src/etl.py

# (Optional) Regenerate charts & PDFs
python src/generate_charts.py
python src/generate_reports.py
```

---

## ☁️ Deploy to Streamlit Community Cloud

1. Push the repository (without `data/raw/`, `data/mart/zippto.duckdb`, `data/mart/orders_all_16w.parquet`, or `__pycache__/`) to `https://github.com/Balaji0088/zippto-night-owl`.
2. Go to [share.streamlit.io](https://share.streamlit.io) and click **New app**.
3. Select:
   - **Repository:** `Balaji0088/zippto-night-owl`
   - **Branch:** `main`
   - **Main file path:** `app.py`
4. Click **Deploy** (no API keys or secrets are required — `OPENAI_API_KEY` is strictly optional inside the UI).
5. Your app loads instantly from the compact `data/mart/` Parquet files committed in the repo.

---

## ✅ Mandatory Requirements Checklist

- [x] **M1 Data quality:** UTC/IST (`102,224` via raw timestamp markers, 0 discrepancy vs `legacy_pos`), duplicates (`3,702` vs `1,133`), 13→4 city spellings, test orders (`917`), `-R` refunds with +6h lag (`10,005`), 896 store-night spine (`₹20,60,800`).
- [x] **M2 Unit economics:** Full CM bridge reconciled (`SUM(allocated) == SUM(spine) == ₹20,60,800`), hour band × city × experiment group × 16 night stores + refund sensitivity.
- [x] **M3 The 12 questions:** Exact verified answers + runnable DuckDB SQL queries (including corrected Q11 & Q12).
- [x] **M4 Experiment readout:** SRM (`p = 0.3389`), city balance, pre-launch placebo (`p = 0.826`), ITT vs conditional separation, CUPED check, Welch + bootstrap CIs, novelty decay (`n = 8` limitation noted) & cohort retention.
- [x] **M5 Dashboard:** Filters (city, hour band, week, experiment group), store drill-down, Trap Toggle, Policy Simulator, graceful missing-file handling, and `Ask AI` shortcut.
- [x] **M6 CFO memo:** Strictly 1-page board brief PDF & Markdown.
- [x] **M7 AI judgment:** Honest documentation of AI assistance, verification steps, pitfall examples & simulated bad-SQL guardrail demo, plus hard-blocked sandboxed SQL execution.
