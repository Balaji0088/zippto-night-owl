# MEMORANDUM — Zippto Night Owl (00:00–04:00 IST)

**To:** CFO & VP Growth  
**From:** Data Analytics (Gen AI)  
**Basis:** 16 weeks cleaned IST data (316,981 delivered orders; 8 weeks post-launch: Sep 28 – Nov 22, 2026)

---

## Decision

> **Fix nights surgically — do NOT do a blanket shutdown, and do NOT roll out free night delivery.**  
> Headline nights lose **−₹6.32L in 8 weeks (−₹41.05L/yr)**, validating the CFO's concern — **but the loss is driven by the ₹25 free-delivery subsidy and under-utilized dark stores in Gurugram & Hyderabad**, not the night window itself. Executing 4 targeted moves swings nights from **−₹41.05L/yr to +₹13.32L/yr (+₹54.37L/yr swing)** while retaining our sticky core night customer base.

| Headline Night CM/Order | BLR & MUM Control (₹25 Fee) | Free-Delivery Lift Decay | Target Annualized Swing |
| :---: | :---: | :---: | :---: |
| **−₹21.52** (vs Day +₹97.17) | **+₹10.58 / +₹4.31** (Profitable!) | **+36.6% → −0.03%** (W9→W16) | **+₹54.37L / yr** |

---

## Three Pieces of Evidence

1. **Density & Subsidy Drive the Loss, Not Night Demand.**  
   At ₹25 delivery fee (control), variable CM is **+₹61.99/order** → breakeven is **37.1 orders/store-night** (₹2,300 fixed store cost). **Bengaluru (45.0/sn, +₹10.58)** and **Mumbai (40.1/sn, +₹4.31)** already clear breakeven in control (100%-control scaled: BLR +₹7.64, W16 +₹12.34; MUM −₹1.11, W16 +₹2.67). **Hyderabad (−₹52.14)** and **Gurugram (−₹50.65)** average only ~23 ord/sn and drive **84% of total night losses** (₹5.29L of ₹6.32L).

2. **Free Delivery Bought a Novelty Spike — Not Lasting Habit or Day Halo.**  
   Clean randomization (N = 42,000; SRM p = 0.339; pre-launch placebo −0.19%, p = 0.826). Overall lift was **+14.86%** (+0.097 ord/user, p < 10⁻⁹), **but decayed linearly at −4.26 pp/week (R² = 0.814, p = 0.0022)**: from **+36.6% (W9) to −0.03% (W16)**. It destroyed **−₹24.73/order** in variable margin (−₹7.47/user total day+night CM, p = 0.020) with **no significant daytime halo** (+0.95%, p = 0.275).

3. **A Sticky Core Night Segment Exists — Just Don't Subsidize It.**  
   Of 8,968 night customers, **85.7% placed 2+ night orders** (driving **95.6% of night volume**). Weekly cohort retention holds flat at **31–34% from W+1 to W+7** — and **Control W+7 retention (33.5%) beats Free Delivery (30.5%)**.

---

## Phased 14-Day Action Plan

| Phase / Action | Projected Impact / Yr | Owner / Timing |
| :--- | :---: | :---: |
| 1. End free night delivery (all users ₹25 fee) | **+₹17.11L** | Growth · Day 1 |
| 2. Pause HYD & GUR nights (re-test 1-hub later) | **+₹28.07L** | Ops · Day 7 |
| 3. Sunset `NIGHT15` promo (90% volume kept) | **+₹2.47L*** | Growth · Day 7 |
| 4. Right-size Mumbai 4 → 3 dark stores (95% kept) | **+₹6.73L** | Ops · Day 14 |
| **Target Run-Rate (−₹41.05L → +₹13.32L)** | **+₹54.37L swing** | Review W+6 |

*\*Under `cost_sheet.json` 22% formula; if Zippto self-funds 100% of `NIGHT15`, benefit increases by +₹8.4L/yr.*

## Key Risks & Mitigations
- **Churn / competitive risk in HYD & GUR:** Keep 22:00–00:00 open; re-enter with 1 central hub only once waitlist hits ≥40 orders/night.
- **Mumbai SLA risk (4 → 3 stores):** Night on-time is 80.7% (15-min SLA). Pre-stage riders at closed catchment borders; rollback if on-time drops <75%.
- **Refund & QC risk:** Night refund rate is **2.72% vs 1.81% day** regardless of delivery speed — audit night picker accuracy and fraud patterns.
- **Sensitivity:** If Zippto absorbs 100% of refunded GMV (instead of 0%), headline night CM drops from −₹21.52 to **−₹34.44/order**.
