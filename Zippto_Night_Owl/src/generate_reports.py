"""
Generate publication-grade PDFs (1-Page CFO Memo + Full Analytical Report)
using ReportLab with Matplotlib's bundled DejaVuSans TrueType fonts so
Unicode glyphs (₹, −, →, ≥, ², ×) render crisply with zero tofu boxes.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm, mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parent.parent
MART_DIR = ROOT / "data" / "mart"
CHART_DIR = ROOT / "reports" / "charts"
REPORTS_DIR = ROOT / "reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

# Register DejaVuSans from matplotlib for full Unicode support (₹, −, →, ≥, ×)
TTF_DIR = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
pdfmetrics.registerFont(TTFont("DejaVu", str(TTF_DIR / "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("DejaVu-Bold", str(TTF_DIR / "DejaVuSans-Bold.ttf")))
pdfmetrics.registerFont(TTFont("DejaVu-Italic", str(TTF_DIR / "DejaVuSans-Oblique.ttf")))
pdfmetrics.registerFontFamily("DejaVu", normal="DejaVu", bold="DejaVu-Bold", italic="DejaVu-Italic")

# Brand colors
NAVY = colors.HexColor("#0F172A")
SLATE = colors.HexColor("#334155")
MUTED = colors.HexColor("#64748B")
TEAL = colors.HexColor("#0D9488")
TEAL_BG = colors.HexColor("#ECFDF5")
CORAL = colors.HexColor("#BE123C")
CORAL_BG = colors.HexColor("#FFF1F2")
AMBER = colors.HexColor("#B45309")
AMBER_BG = colors.HexColor("#FFFBEB")
LIGHT_BG = colors.HexColor("#F8FAFC")
BORDER = colors.HexColor("#CBD5E1")
GRID = colors.HexColor("#E2E8F0")


def styles():
    s = {}
    s["title"] = ParagraphStyle("title", fontName="DejaVu-Bold", fontSize=15.5, textColor=colors.white, leading=19)
    s["subtitle"] = ParagraphStyle("subtitle", fontName="DejaVu", fontSize=8.2, textColor=colors.HexColor("#CBD5E1"), leading=11)
    s["h1"] = ParagraphStyle("h1", fontName="DejaVu-Bold", fontSize=11.5, textColor=NAVY, spaceBefore=10, spaceAfter=4, leading=14)
    s["h2"] = ParagraphStyle("h2", fontName="DejaVu-Bold", fontSize=9.2, textColor=TEAL, spaceBefore=6, spaceAfter=2, leading=11.5)
    s["body"] = ParagraphStyle("body", fontName="DejaVu", fontSize=7.9, textColor=SLATE, leading=11, spaceAfter=3)
    s["body_sm"] = ParagraphStyle("body_sm", fontName="DejaVu", fontSize=7.0, textColor=SLATE, leading=9.4, spaceAfter=2)
    s["body_bold"] = ParagraphStyle("body_bold", fontName="DejaVu-Bold", fontSize=7.8, textColor=NAVY, leading=10.5)
    s["kpi_lbl"] = ParagraphStyle("kpi_lbl", fontName="DejaVu-Bold", fontSize=6.4, textColor=MUTED, leading=8, alignment=1)
    s["kpi_val"] = ParagraphStyle("kpi_val", fontName="DejaVu-Bold", fontSize=11.2, textColor=NAVY, leading=13.5, alignment=1)
    s["kpi_sub"] = ParagraphStyle("kpi_sub", fontName="DejaVu", fontSize=6.3, textColor=SLATE, leading=8, alignment=1)
    s["tbl_hdr"] = ParagraphStyle("tbl_hdr", fontName="DejaVu-Bold", fontSize=6.8, textColor=colors.white, leading=8.8)
    s["tbl_cell"] = ParagraphStyle("tbl_cell", fontName="DejaVu", fontSize=6.6, textColor=SLATE, leading=8.5)
    s["tbl_code"] = ParagraphStyle("tbl_code", fontName="DejaVu", fontSize=5.8, textColor=NAVY, leading=7.4)
    s["caption"] = ParagraphStyle("caption", fontName="DejaVu-Italic", fontSize=6.5, textColor=MUTED, leading=8.5, spaceBefore=2, spaceAfter=4)
    return s


def footer_cb(title_text: str):
    def _draw(canvas, doc):
        canvas.saveState()
        canvas.setFont("DejaVu", 6.5)
        canvas.setFillColor(MUTED)
        canvas.drawString(doc.leftMargin, 9 * mm, f"Zippto Night Owl Analysis  |  {title_text}")
        canvas.drawRightString(A4[0] - doc.rightMargin, 9 * mm, f"Page {doc.page}")
        canvas.restoreState()
    return _draw


def build_cfo_memo(summary: dict, return_story: bool = False):
    st = styles()
    out_path = REPORTS_DIR / "CFO_Memo_1Page.pdf"
    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=1.25 * cm,
        rightMargin=1.25 * cm,
        topMargin=0.9 * cm,
        bottomMargin=1.0 * cm,
    )
    W = A4[0] - doc.leftMargin - doc.rightMargin
    story = []

    # Dark Navy Banner Header
    banner = Table(
        [[
            Paragraph("MEMORANDUM — ZIPPTO NIGHT OWL (00:00–04:00 IST)", ParagraphStyle("b0", fontName="DejaVu-Bold", fontSize=7.2, textColor=colors.HexColor("#FBBF24"), leading=9)),
            Paragraph("CONFIDENTIAL · BOARD BRIEF", ParagraphStyle("b1", fontName="DejaVu-Bold", fontSize=6.8, textColor=colors.HexColor("#94A3B8"), alignment=2)),
        ],
        [
            Paragraph("Fix Nights Surgically — Don’t Kill Them, End Free Delivery", ParagraphStyle("bt", fontName="DejaVu-Bold", fontSize=13.5, textColor=colors.white, leading=16)),
            "",
        ],
        [
            Paragraph("<b>To:</b> CFO & VP Growth &nbsp;&nbsp;|&nbsp;&nbsp; <b>From:</b> Data Analytics (Gen AI) &nbsp;&nbsp;|&nbsp;&nbsp; <b>Data:</b> 16w cleaned IST orders (316,981 delivered; 8w post-launch)", ParagraphStyle("bs", fontName="DejaVu", fontSize=6.9, textColor=colors.HexColor("#CBD5E1"), leading=9)),
            "",
        ]],
        colWidths=[W * 0.72, W * 0.28],
    )
    banner.setStyle(TableStyle([
        ("SPAN", (0, 1), (1, 1)),
        ("SPAN", (0, 2), (1, 2)),
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("LEFTPADDING", (0, 0), (-1, -1), 11),
        ("RIGHTPADDING", (0, 0), (-1, -1), 11),
        ("TOPPADDING", (0, 0), (-1, 0), 9),
        ("BOTTOMPADDING", (0, 2), (-1, 2), 9),
        ("LINEBELOW", (0, 2), (-1, 2), 2.5, colors.HexColor("#F59E0B")),
    ]))
    story.append(banner)
    story.append(Spacer(1, 6))

    # Decision Callout Box
    dec_box = Table(
        [[Paragraph(
            "<b>DECISION: KEEP &amp; RE-PRICE NIGHTS — DO NOT DO A BLANKET SHUTDOWN, DO NOT ROLL OUT FREE DELIVERY.</b><br/>"
            "Both teams are half-right. Headline nights lose <b>−₹6.32L in 8 weeks (−₹41.0L/yr)</b>, validating the CFO’s alarm — "
            "but <b>the burn is caused by the ₹25 free-delivery subsidy and under-utilized dark stores in Gurugram &amp; Hyderabad</b>, not by the night window itself. "
            "Implementing 4 surgical actions flips nights from <b>−₹41.05L/yr to +₹13.32L/yr (+₹54.37L/yr swing)</b> while preserving our core sticky night segment.",
            ParagraphStyle("dec", fontName="DejaVu", fontSize=7.4, textColor=NAVY, leading=10.2),
        )]],
        colWidths=[W],
    )
    dec_box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), AMBER_BG),
        ("LINEBEFORE", (0, 0), (0, -1), 3.5, colors.HexColor("#F59E0B")),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(dec_box)
    story.append(Spacer(1, 6))

    # 4 KPI Strip
    pb = summary["policy_bridge"]
    kpis = [
        ("HEADLINE NIGHT CM / ORDER", "−₹21.52", "vs Day +₹97.17 (−₹6.32L / 8w)", CORAL),
        ("BLR & MUM CONTROL (₹25 FEE)", "+₹10.58 / +₹4.31", "Already margin-positive!", TEAL),
        ("FREE-DELIVERY LIFT DECAY", "+36.6% → −0.03%", "W9→W16 (p = 0.0022; n=8 wks)", CORAL),
        ("TARGET ANNUALIZED SWING", f"+₹{pb['total_swing_yr_lakhs']:.1f}L / yr", f"−₹{abs(pb['status_quo_yr_lakhs']):.1f}L → +₹{pb['target_run_rate_yr_lakhs']:.1f}L", TEAL),
    ]
    k_tbl = Table(
        [[
            [Paragraph(lbl, st["kpi_lbl"]),
             Paragraph(val, ParagraphStyle("kv", fontName="DejaVu-Bold", fontSize=10.5, textColor=col, leading=13, alignment=1)),
             Paragraph(sub, st["kpi_sub"])]
            for lbl, val, sub, col in kpis
        ]],
        colWidths=[W / 4.0] * 4,
    )
    k_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
        ("BOX", (0, 0), (-1, -1), 0.6, BORDER),
        ("INNERGRID", (0, 0), (-1, -1), 0.6, BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(k_tbl)
    story.append(Spacer(1, 7))

    # 3 Pieces of Evidence
    story.append(Paragraph("THREE PIECES OF EVIDENCE (POST-LAUNCH CLEANED DATA: 173,726 DELIVERED ORDERS; 29,343 NIGHT)", st["h2"]))
    ev_rows = [
        [Paragraph("<b>1. Density &amp; Subsidy Drive the Loss, Not Night Demand.</b><br/>"
                   "At ₹25 delivery fee (control), variable CM is <b>+₹61.99/order</b> — breakeven is <b>37.1 orders/store-night</b> (₹2,300 fixed store cost). "
                   "<b>Bengaluru (45.0/sn, +₹10.58)</b> and <b>Mumbai (40.1/sn, +₹4.31)</b> already clear breakeven in control. "
                   "Even scaled to 100%-control run-rate, Bengaluru stays profitable (+₹7.64/ord; W16 run-rate +₹12.34) and Mumbai sits near breakeven (−₹1.11; W16 +₹2.67). "
                   "By contrast, <b>Hyderabad (−₹52.14)</b> and <b>Gurugram (−₹50.65)</b> average only ~23 ord/sn — driving <b>84% of total night losses</b> (₹5.29L of ₹6.32L).", st["body_sm"])],
        [Paragraph("<b>2. Free Delivery Bought a Novelty Spike — Not Incremental Habit or Day Spillover.</b><br/>"
                   "Randomization is clean (N=42,000; SRM p=0.339; pre-launch placebo diff −0.19%, p=0.826). Overall lift was <b>+14.86%</b> (+0.097 orders/user, p&lt;10⁻⁹), "
                   "<b>but weekly lift decayed linearly at −4.26 pp/week (R²=0.81, p=0.0022)</b>: from <b>+36.6% in W9 to −0.03% (zero) in W16</b>. "
                   "It destroyed <b>−₹24.73/order</b> in variable margin (−₹7.47/user total day+night CM, p=0.020) and produced <b>no significant daytime halo</b> (+0.95%, p=0.275).", st["body_sm"])],
        [Paragraph("<b>3. A Sticky Core Night Segment Exists — Just Don’t Subsidize It.</b><br/>"
                   "Of 8,968 night customers, <b>85.7% placed 2+ night orders</b> (generating <b>95.6% of night volume</b>). Weekly cohort retention holds flat at <b>31–34% from W+1 to W+7</b> — "
                   "and <b>Control W+7 retention (33.5%) beats Free Delivery (30.5%)</b>. Growth’s habit thesis holds for the window itself, not the ₹25 subsidy.", st["body_sm"])],
    ]
    ev_tbl = Table(ev_rows, colWidths=[W])
    ev_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
        ("BOX", (0, 0), (-1, -1), 0.5, GRID),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, GRID),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(ev_tbl)
    story.append(Spacer(1, 6))

    # Dual Embedded Charts
    img_left = Image(str(CHART_DIR / "03_city_quadrant_breakeven.png"), width=W * 0.495, height=W * 0.495 * 4.8 / 10.5)
    img_right = Image(str(CHART_DIR / "04_novelty_decay_curve.png"), width=W * 0.495, height=W * 0.495 * 4.3 / 11.5)
    ch_tbl = Table([[img_left, img_right]], colWidths=[W * 0.5, W * 0.5])
    ch_tbl.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 1),
        ("RIGHTPADDING", (0, 0), (-1, -1), 1),
        ("TOPPADDING", (0, 0), (-1, -1), 1),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
    ]))
    story.append(ch_tbl)
    story.append(Spacer(1, 6))

    # 2-column bottom: Action Plan Table + Risks & Mitigations
    plan_data = [
        [Paragraph("Phase / Action", st["tbl_hdr"]), Paragraph("Impact / Yr", st["tbl_hdr"]), Paragraph("Owner / Timing", st["tbl_hdr"])],
        [Paragraph("<b>1. End free night delivery</b> (all ₹25 fee)", st["tbl_cell"]), Paragraph("<b>+₹17.11L</b>", st["tbl_cell"]), Paragraph("Growth · Day 1", st["tbl_cell"])],
        [Paragraph("<b>2. Pause HYD &amp; GUR nights</b> (re-test 1-hub)", st["tbl_cell"]), Paragraph("<b>+₹28.07L</b>", st["tbl_cell"]), Paragraph("Ops · Day 7", st["tbl_cell"])],
        [Paragraph("<b>3. Sunset NIGHT15 promo</b> (90% vol kept)", st["tbl_cell"]), Paragraph("<b>+₹2.47L*</b>", st["tbl_cell"]), Paragraph("Growth · Day 7", st["tbl_cell"])],
        [Paragraph("<b>4. Right-size MUM 4→3 stores</b> (95% kept)", st["tbl_cell"]), Paragraph("<b>+₹6.73L</b>", st["tbl_cell"]), Paragraph("Ops · Day 14", st["tbl_cell"])],
        [Paragraph("<b>TARGET RUN-RATE</b> (−₹41.05L → +₹13.32L)", st["tbl_cell"]), Paragraph("<b>+₹54.37L swing</b>", st["tbl_cell"]), Paragraph("Review W+6", st["tbl_cell"])],
    ]
    plan_tbl = Table(plan_data, colWidths=[W * 0.31, W * 0.12, W * 0.12])
    plan_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("BACKGROUND", (0, 5), (-1, 5), TEAL_BG),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3.2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.2),
    ]))

    risks_html = (
        "<b>Key Risks &amp; Mitigations</b><br/>"
        "• <b>Competitor / churn risk</b> (HYD &amp; GUR pause): Communicate clearly; keep 22–24h open; re-enter with 1 central hub only when waitlist hits ≥40 ord/night.<br/>"
        "• <b>SLA slip in Mumbai (4→3 stores)</b>: Night on-time is 80.7% (15-min SLA). Pre-stage riders at closed catchment boundary; rollback if on-time drops &lt;75%.<br/>"
        "• <b>Refund &amp; promo exposure</b>: Night refund rate is <b>2.72% vs 1.81% day</b> independent of speed — audit night picker QC. <i>*If Zippto funds 100% of NIGHT15 (not 22%), benefit is +₹8.4L/yr higher.</i><br/>"
        "• <b>Sensitivity check</b>: If Zippto absorbs 100% of refunded GMV, headline night CM worsens from −₹21.52 to <b>−₹34.44/ord</b> — reinforcing immediate action."
    )
    risk_box = Table([[Paragraph(risks_html, ParagraphStyle("rk", fontName="DejaVu", fontSize=6.45, textColor=SLATE, leading=8.7))]], colWidths=[W * 0.43])
    risk_box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), CORAL_BG),
        ("LINEBEFORE", (0, 0), (0, -1), 2.8, CORAL),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))

    bot_tbl = Table([[plan_tbl, "", risk_box]], colWidths=[W * 0.55, W * 0.02, W * 0.43])
    bot_tbl.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    story.append(Paragraph("PHASED 14-DAY ACTION PLAN &amp; KEY RISKS", st["h2"]))
    story.append(bot_tbl)
    story.append(Spacer(1, 5))

    # Compact footer note about AI guardrail + repo
    story.append(HRFlowable(width="100%", thickness=0.6, color=GRID, spaceAfter=3))
    story.append(Paragraph(
        "<b>Data Assurance:</b> Reconciled in DuckDB SQL — 340,249 raw → 316,981 delivered (3,702 dup order_ids removed; 102,224 UTC rows converted to IST; 917 test rows dropped; 10,005 −R refunds linked; all 896 store-nights charged ₹2,300). Full SQL, interactive simulator &amp; Gen AI SQL Copilot in accompanying Streamlit app &amp; report.",
        ParagraphStyle("fn", fontName="DejaVu", fontSize=6.1, textColor=MUTED, leading=8.0),
    ))

    if return_story:
        return story
    doc.build(story, onFirstPage=footer_cb("1-Page CFO Decision Memo (M6)"), onLaterPages=footer_cb("1-Page CFO Decision Memo (M6)"))
    print(f"✅ Built {out_path}")


def build_full_report(summary: dict, return_story: bool = False, width_override: float | None = None):
    st = styles()
    out_path = REPORTS_DIR / "Zippto_Night_Owl_Full_Report.pdf"
    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=1.35 * cm,
        rightMargin=1.35 * cm,
        topMargin=1.15 * cm,
        bottomMargin=1.25 * cm,
    )
    W = width_override if width_override is not None else (A4[0] - doc.leftMargin - doc.rightMargin)
    story = []
    aud = summary["audit"]
    q = summary["questions"]

    # Cover Header
    cover = Table(
        [[Paragraph("ZIPPTO NIGHT OWL — COMPLETE ANALYTICAL REPORT", ParagraphStyle("ct0", fontName="DejaVu-Bold", fontSize=8, textColor=colors.HexColor("#FBBF24")))],
         [Paragraph("Midnight Delivery Unit Economics, A/B Test &amp; AI Governance", ParagraphStyle("ct1", fontName="DejaVu-Bold", fontSize=17.5, textColor=colors.white, leading=22))],
         [Paragraph("India AI Open / Data Analyst (Gen AI) Build · Mandatory Requirements M1–M7 &amp; Business Questions Q1–Q12<br/>Dataset: 340,249 raw rows (16 weeks, 3 Aug – 22 Nov 2026) · Engine: DuckDB SQL + SciPy + Plotly + Streamlit", ParagraphStyle("ct2", fontName="DejaVu", fontSize=8.0, textColor=colors.HexColor("#CBD5E1"), leading=11.5))]],
        colWidths=[W],
    )
    cover.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("LEFTPADDING", (0, 0), (-1, -1), 16),
        ("RIGHTPADDING", (0, 0), (-1, -1), 16),
        ("TOPPADDING", (0, 0), (-1, 0), 22),
        ("BOTTOMPADDING", (0, 2), (-1, 2), 22),
        ("LINEBELOW", (0, 2), (-1, 2), 3.5, colors.HexColor("#F59E0B")),
    ]))
    story.append(cover)
    story.append(Spacer(1, 14))

    story.append(Paragraph("Executive Summary &amp; Final Decision", st["h1"]))
    story.append(Paragraph(
        "Zippto launched 00:00–04:00 IST delivery across 4 cities (Bengaluru, Mumbai, Gurugram, Hyderabad) on 28 September 2026, waiving the ₹25 delivery fee for a random half of its 42,000 users. "
        "Over 8 post-launch weeks, night orders generated <b>29,343 delivered orders (16.89% share)</b>, <b>₹1.36 Cr net GMV</b>, and a headline contribution margin loss of <b>−₹6.32 Lakhs (−₹21.52/order, annualized −₹41.05L/yr)</b>. "
        "Superficial analysis says <i>'shut down nights.'</i> Rigorous analysis reveals a far better move: <b>(1) End free delivery</b> (lift decayed from +36.6% in W9 to −0.03% in W16), "
        "<b>(2) Pause Hyderabad &amp; Gurugram nights</b> (84% of losses; ~23 ord/store-night vs 37.1 breakeven), "
        "<b>(3) Sunset NIGHT15 promo</b>, and <b>(4) Right-size Mumbai 4→3 dark stores</b>. Projected impact: <b>+₹54.37L/yr swing (−₹41.05L → +₹13.32L/yr)</b>.",
        st["body"],
    ))
    story.append(Spacer(1, 8))

    # M1 Data Quality Section
    story.append(Paragraph("M1. Data Quality Audit &amp; Cleaning Reconciliation", st["h1"]))
    m1_data = [
        [Paragraph("Issue", st["tbl_hdr"]), Paragraph("Before (Raw)", st["tbl_hdr"]), Paragraph("Impact If Ignored", st["tbl_hdr"]), Paragraph("Fix &amp; After", st["tbl_hdr"])],
        [Paragraph("Mixed UTC &amp; IST Timestamps", st["tbl_cell"]), Paragraph(f"{aud['raw_utc_rows']:,} UTC rows (legacy_pos)", st["tbl_cell"]), Paragraph("12,071 post-launch orders flip Day↔Night; 171 cross launch date", st["tbl_cell"]), Paragraph("Parse ISO 'Z' + 05:30 IST. 04–06 AM closure gap aligns perfectly.", st["tbl_cell"])],
        [Paragraph("Duplicate order_id Rows", st["tbl_cell"]), Paragraph(f"{aud['total_raw_dup_rows']:,} dups ({aud['non_test_dup_rows']:,} non-test + {aud['test_dup_rows']} test)", st["tbl_cell"]), Paragraph(f"Exact-row dedup finds only {aud['exact_row_dups']:,} (misses {aud['cross_system_or_spelling_dups']:,} cross-TZ/spelling pairs)", st["tbl_cell"]), Paragraph("Canonicalize then ROW_NUMBER() PARTITION BY order_id. 0 dups left.", st["tbl_cell"])],
        [Paragraph("City Spelling Variants", st["tbl_cell"]), Paragraph(f"{aud['raw_city_dirty_rows']:,} non-canonical rows (13 strings)", st["tbl_cell"]), Paragraph("Fragments KPIs across BLR, Bangalore, bengaluru , Bombay, Hyd...", st["tbl_cell"]), Paragraph("TRIM+LOWER lookup map → exactly 4 canonical cities.", st["tbl_cell"])],
        [Paragraph("QA Test Orders (is_test=True)", st["tbl_cell"]), Paragraph(f"{aud['raw_test_rows']:,} raw ({aud['unique_test_orders']} unique; C_TEST_QA)", st["tbl_cell"]), Paragraph("Pollutes metrics &amp; holds all 163 discount &gt; GMV anomalies", st["tbl_cell"]), Paragraph("Filter WHERE NOT is_test. 0 test orders; 0 discount &gt; GMV.", st["tbl_cell"])],
        [Paragraph("Refunds as −R Negative Rows", st["tbl_cell"]), Paragraph(f"{aud['clean_refund_rows']:,} deduped REFUNDED rows", st["tbl_cell"]), Paragraph("Naive join matches 0 rows; +6.0h lag flips 4,303 Day↔Night", st["tbl_cell"]), Paragraph("Strip '-R' suffix &amp; join to parent order (10,005/10,005 matched).", st["tbl_cell"])],
        [Paragraph("Cancelled Orders", st["tbl_cell"]), Paragraph(f"{aud['clean_cancelled_rows']:,} deduped CANCELLED rows", st["tbl_cell"]), Paragraph("No delivered_minutes; non-realized GMV", st["tbl_cell"]), Paragraph("Excluded from delivered KPIs; audited separately (4.1% night vs 2.5% day).", st["tbl_cell"])],
        [Paragraph("Store-Night Fixed Cost Spine", st["tbl_cell"]), Paragraph("16 night-enabled stores × 56 nights", st["tbl_cell"]), Paragraph("Omitting empty store-nights understates ₹2,300/sn cost", st["tbl_cell"]), Paragraph("CROSS JOIN GENERATE_SERIES → 896 store-nights = ₹20,60,800.", st["tbl_cell"])],
    ]
    t_m1 = Table(m1_data, colWidths=[W * 0.22, W * 0.22, W * 0.29, W * 0.27])
    t_m1.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(t_m1)
    story.append(Spacer(1, 6))
    story.append(Image(str(CHART_DIR / "01_tz_alignment_proof.png"), width=W, height=W * 4.2 / 11.5))
    story.append(Paragraph("Figure 1: Forensic proof of UTC→IST fix. Converting legacy_pos by +05:30 aligns every peak and reveals the exact 04:00–06:00 AM store closure gap.", st["caption"]))

    # Page 2: M2 Unit Economics
    story.append(PageBreak())
    story.append(Paragraph("M2. Unit Economics &amp; Contribution Margin Analysis", st["h1"]))
    story.append(Paragraph(
        "Formula per <code>cost_sheet.json</code>: <b>Net Revenue = 22% × (GMV − Discount) + Delivery Fee</b>; "
        "<b>CM/Order = Net Revenue − Rider Cost − ₹7 Packaging − Allocated Store-Night Fixed Cost (₹2,300 / orders on that store-night)</b>. "
        "Daytime hours (06–23 IST) print +₹90 to +₹99/order CM. Night hours (00–04 IST) lose −₹21.52/order headline due to three compounding drags: "
        "₹100 lower AOV (₹475 vs ₹575), ₹23 higher rider cost (₹58 vs ₹34.81), and ₹70.23 allocated fixed store cost.",
        st["body"],
    ))
    story.append(Image(str(CHART_DIR / "02_cm_waterfall_day_vs_night.png"), width=W, height=W * 4.3 / 11.2))
    story.append(Paragraph("Figure 2: Side-by-side unit economics bridge for Day (+₹97.17) vs Night (−₹21.52) orders since launch.", st["caption"]))
    story.append(Spacer(1, 4))
    story.append(Image(str(CHART_DIR / "03_city_quadrant_breakeven.png"), width=W * 0.96, height=W * 0.96 * 4.8 / 10.5))
    story.append(Paragraph("Figure 3: Night CM/order vs store-night density by City × Experiment Group. Under paid ₹25 delivery (control), Bengaluru (+₹10.58) &amp; Mumbai (+₹4.31) clear the 37.1 orders/store-night breakeven.", st["caption"]))

    # Sensitivity mini table
    sens_data = [
        [Paragraph("Accounting Basis / Sensitivity", st["tbl_hdr"]), Paragraph("Day CM / Order", st["tbl_hdr"]), Paragraph("Night CM / Order", st["tbl_hdr"]), Paragraph("8-Week Night Total", st["tbl_hdr"])],
        [Paragraph("<b>Canonical (cost_sheet.json formula)</b>", st["tbl_cell"]), Paragraph("+₹97.17", st["tbl_cell"]), Paragraph("<b>−₹21.52</b>", st["tbl_cell"]), Paragraph("−₹6,31,513", st["tbl_cell"])],
        [Paragraph("Refund claws back 22% gross margin", st["tbl_cell"]), Paragraph("+₹94.88", st["tbl_cell"]), Paragraph("−₹24.36", st["tbl_cell"]), Paragraph("−₹7,14,795", st["tbl_cell"])],
        [Paragraph("Severe: Zippto absorbs 100% refunded GMV", st["tbl_cell"]), Paragraph("+₹86.76", st["tbl_cell"]), Paragraph("−₹34.44", st["tbl_cell"]), Paragraph("−₹10,10,512", st["tbl_cell"])],
    ]
    t_sens = Table(sens_data, colWidths=[W * 0.42, W * 0.18, W * 0.18, W * 0.22])
    t_sens.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [TEAL_BG, colors.white, CORAL_BG]),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
    ]))
    story.append(Spacer(1, 5))
    story.append(Paragraph("Refund Accounting Sensitivity (Commercial Rigor Check)", st["h2"]))
    story.append(t_sens)

    # Page 3: M3 12 Questions Answer Table
    story.append(PageBreak())
    story.append(Paragraph("M3. The 12 Business Questions — Verified Answers &amp; DuckDB SQL Queries", st["h1"]))
    story.append(Paragraph("All answers use cleaned, delivered orders, IST timestamps, deduplicated canonical <code>order_id</code>s, linked <code>−R</code> refunds, and the 896 store-night fixed-cost spine. Full scripts live in <code>sql/03_12_questions.sql</code>.", st["body"]))

    q2_str = "; ".join(f"#{r['rank']} {r['city']} ₹{r['net_gmv']/1e7:.2f} Cr" for r in q["q2_net_gmv_by_city"])
    q4_m = {r["daypart"]: r["aov"] for r in q["q4_aov"]}
    q5_m = {r["daypart"]: r["on_time_pct"] for r in q["q5_on_time"]}
    q6_m = {r["daypart"]: r["cm_per_order"] for r in q["q6_cm_per_order"]}
    q9_m = {r["daypart"]: r["refund_rate_pct"] for r in q["q9_refund_rate"]}
    q12_g = {r["experiment_group"]: r for r in q["q12_experiment"]["groups"]}

    q_rows = [
        ("Q1", "Delivered orders after cleaning (16w)", f"{q['q1_delivered_16w']:,}", "SELECT COUNT(*) FROM fact_delivered_orders;"),
        ("Q2", "Net GMV by city since launch (ranked)", q2_str, "SELECT RANK() OVER (ORDER BY SUM(net_gmv) DESC), city, ROUND(SUM(net_gmv),2) FROM fact_delivered_orders WHERE since_launch GROUP BY city;"),
        ("Q3", "Share of orders that are night (%)", f"{q['q3_night_share']['night_share_pct']:.2f}% ({int(q['q3_night_share']['night_orders']):,}/{int(q['q3_night_share']['total_orders']):,})", "SELECT ROUND(AVG(CASE WHEN is_night THEN 100.0 ELSE 0 END),4) FROM fact_delivered_orders WHERE since_launch;"),
        ("Q4", "Average order value (GMV) since launch", f"Night ₹{q4_m['Night']:.2f} | Day ₹{q4_m['Day']:.2f}", "SELECT daypart, ROUND(AVG(gmv),2) FROM fact_delivered_orders WHERE since_launch GROUP BY daypart;"),
        ("Q5", "On-time % since launch", f"Night {q5_m['Night']:.2f}% | Day {q5_m['Day']:.2f}%", "SELECT daypart, ROUND(AVG(CASE WHEN on_time THEN 100.0 ELSE 0 END),4) FROM fact_delivered_orders WHERE since_launch GROUP BY daypart;"),
        ("Q6", "Contribution margin / order", f"Night −₹{abs(q6_m['Night']):.2f} | Day +₹{q6_m['Day']:.2f}", "SELECT daypart, ROUND(AVG(cm_order),2) FROM fact_delivered_orders WHERE since_launch GROUP BY daypart; -- 896 store-night spine"),
        ("Q7", "City with most negative night CM/ord", "Hyderabad (−₹52.14/ord; −₹2.64L) [GUR −₹50.65]", "SELECT city, ROUND(AVG(cm_order),2) cm_po FROM fact_delivered_orders WHERE since_launch AND is_night GROUP BY city ORDER BY cm_po;"),
        ("Q8", "Night repeat rate (≥2 night orders)", f"{q['q8_night_repeat']['repeat_rate_pct']:.2f}% ({int(q['q8_night_repeat']['repeat_customers']):,}/{int(q['q8_night_repeat']['total_night_customers']):,})", "WITH cn AS (SELECT customer_id, COUNT(*) c FROM fact_delivered_orders WHERE since_launch AND is_night GROUP BY 1) SELECT ROUND(AVG(CASE WHEN c>=2 THEN 100.0 ELSE 0 END),4) FROM cn;"),
        ("Q9", "Refund rate (% of GMV)", f"Night {q9_m['Night']:.2f}% | Day {q9_m['Day']:.2f}%", "SELECT daypart, ROUND(SUM(refund_abs)*100.0/SUM(gmv),4) FROM fact_delivered_orders WHERE since_launch GROUP BY daypart;"),
        ("Q10", "Duplicate order rows removed", "3,702 raw (3,685 non-test + 17 test) [1,133 exact]", "SELECT (SELECT COUNT(*) FROM stg_orders) - (SELECT COUNT(DISTINCT order_id) FROM stg_orders);"),
        ("Q11", "Raw rows stamped in UTC", f"{q['q11_raw_utc_rows']:,} (all end in 'Z'; matches legacy_pos)", "SELECT SUM(CASE WHEN regexp_matches(TRIM(created_at), '(Z|\\\\+00:00|UTC|GMT)$') THEN 1 ELSE 0 END) AS raw_utc_rows FROM raw_orders;"),
        ("Q12", "Exp: night orders/user &amp; % lift", f"Free {q12_g['free_delivery']['orders_per_user']:.4f} | Ctrl {q12_g['control']['orders_per_user']:.4f} (+{q['q12_experiment']['lift_pct']:.2f}%)", "WITH a AS (SELECT experiment_group, COUNT(*) assigned_users FROM raw_experiment GROUP BY 1), n AS (SELECT experiment_group, COUNT(*) night_orders FROM fact_delivered_orders WHERE since_launch AND is_night GROUP BY 1) SELECT a.experiment_group, n.night_orders*1.0/a.assigned_users opu FROM a JOIN n USING (experiment_group);"),
    ]
    q_tbl_data = [[Paragraph("#", st["tbl_hdr"]), Paragraph("Business Question", st["tbl_hdr"]), Paragraph("Verified Answer", st["tbl_hdr"]), Paragraph("DuckDB SQL Query", st["tbl_hdr"])]]
    for num, qu, ans, sql in q_rows:
        q_tbl_data.append([Paragraph(f"<b>{num}</b>", st["tbl_cell"]), Paragraph(qu, st["tbl_cell"]), Paragraph(f"<b>{ans}</b>", st["tbl_cell"]), Paragraph(sql, st["tbl_code"])])
    t_q = Table(q_tbl_data, colWidths=[W * 0.055, W * 0.255, W * 0.27, W * 0.42])
    t_q.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(t_q)

    # Page 4: M4 Experiment Readout
    story.append(PageBreak())
    story.append(Paragraph("M4. Free-Delivery A/B Experiment Readout &amp; Novelty Effect", st["h1"]))
    story.append(Paragraph(
        "<b>Randomisation Integrity:</b> 42,000 customers split 20,902 Control (49.77%) vs 21,098 Free Delivery (50.23%) — SRM χ² = 0.9147, <b>p = 0.3389</b> (all 4 cities pass individually, p ≥ 0.24). "
        "Pre-launch 8-week placebo check confirms zero bias (orders/user diff −0.19%, p = 0.826; GMV/user diff −0.56%, p = 0.534). "
        "<b>CUPED &amp; Limitations:</b> pre-launch ordering correlates weakly with night ordering (r = 0.0082, variance reduction = 0.01%), so we report raw Welch t-tests and 2,000-resample bootstrap CIs. "
        "Note: the weekly novelty regression is fitted on <b>only n = 8 weekly observations (df = 6)</b>; confirm steady-state elasticity with a post-W16 holdout before permanently locking pricing.",
        st["body"],
    ))
    story.append(Image(str(CHART_DIR / "04_novelty_decay_curve.png"), width=W, height=W * 4.3 / 11.5))
    story.append(Paragraph("Figure 4: Weekly free-delivery lift collapses from +36.6% (W9) to −0.03% (W16) at −4.26 pp/week (R²=0.814, p=0.0022).", st["caption"]))
    story.append(Spacer(1, 4))
    story.append(Image(str(CHART_DIR / "05_experiment_forest_plot.png"), width=W * 0.96, height=W * 0.96 * 4.9 / 10.2))
    story.append(Paragraph("Figure 5: Forest plot of ITT &amp; conditional effects (95% Welch CIs). Frequency jumps +13.0%, AOV &amp; conversion are flat, day spillover is null (+0.95%, p=0.275), and margin drops −31.0%.", st["caption"]))

    # Page 5: Habit, Action Plan & M7 AI Judgment
    story.append(PageBreak())
    story.append(Paragraph("Habit Retention &amp; Strategic Action Plan", st["h1"]))
    story.append(Image(str(CHART_DIR / "06_cohort_retention_and_policy.png"), width=W, height=W * 4.4 / 11.8))
    story.append(Paragraph("Figure 6: Flat ~32% weekly night cohort retention confirms a genuine core segment; 4 surgical levers swing night CM by +₹54.37L/yr.", st["caption"]))
    story.append(Spacer(1, 8))

    story.append(Paragraph("M7. AI Judgment — Where AI Assisted, Verification &amp; Failure Modes", st["h1"]))
    ai_data = [
        [Paragraph("Dimension", st["tbl_hdr"]), Paragraph("Specific Details from This Build", st["tbl_hdr"])],
        [Paragraph("<b>Where AI Assisted</b>", st["tbl_cell"]),
         Paragraph("Accelerated DuckDB SQL scaffolding for the 896 store-night spine, vectorized Welch/bootstrap statistical helpers, Plotly/ReportLab layout code, and powers the offline-capable <b>Ask Zippto Data SQL Copilot</b> (Tab 7 of the Streamlit app).", st["tbl_cell"])],
        [Paragraph("<b>How Findings Were Verified</b>", st["tbl_cell"]),
         Paragraph("Every metric was cross-checked across <b>two independent engines</b> (DuckDB SQL vs pandas/SciPy). Automated assertions verified: (a) 0 differences on canonicalized dup pairs, (b) 10,005/10,005 −R refund parent matches, (c) 0 discrepancies between raw UTC markers and legacy_pos, (d) exact ₹20,60,800 store-night cost reconciliation, and (e) the 04–06 AM closure gap alignment proving UTC→IST conversion.", st["tbl_cell"])],
        [Paragraph("<b>Naive AI Failure Modes &amp; Simulated Guardrail Demo</b>", st["tbl_cell"]),
         Paragraph("<b>Pitfall 1 (Dedup trap):</b> <code>df.drop_duplicates()</code> finds only <b>1,133</b> exact duplicates instead of <b>3,702</b> — missing <b>2,569</b> cross-system pairs whose <code>created_at</code> (UTC vs IST) or city spelling differed.<br/>"
                   "<b>Pitfall 2 (Refund join trap):</b> Direct join on <code>order_id</code> returns <b>0 matches</b> (missing the <code>−R</code> suffix) and using refund timestamps misclassifies <b>4,303</b> refunds across Day/Night due to the exact +6.0h lag.<br/>"
                   "<b>Simulated Guardrail Demo (Prompt #8):</b> An intentionally flawed simulated LLM query uses raw UTC-mixed <code>hour_raw</code> (12,071 post-launch orders flipped) and omits ₹2,300/store-night fixed cost — falsely reporting <b>+₹55.52/ord</b> instead of <b>−₹21.52/ord</b>. Our strict guardrail returns <code>FAIL</code> and <b>completely blocks execution</b> (plus enforces single SELECT/WITH + <code>enable_external_access=false</code>).", st["tbl_cell"])],
    ]
    t_ai = Table(ai_data, colWidths=[W * 0.24, W * 0.76])
    t_ai.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("BACKGROUND", (0, 1), (-1, 1), LIGHT_BG),
        ("BACKGROUND", (0, 2), (-1, 2), TEAL_BG),
        ("BACKGROUND", (0, 3), (-1, 3), CORAL_BG),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(t_ai)
    story.append(Spacer(1, 10))

    story.append(Paragraph("Reproducibility &amp; Deliverables Checklist", st["h1"]))
    chk_data = [
        [Paragraph("Req.", st["tbl_hdr"]), Paragraph("Deliverable Artifact", st["tbl_hdr"]), Paragraph("Status", st["tbl_hdr"])],
        [Paragraph("M1", st["tbl_cell"]), Paragraph("Data quality audit &amp; DuckDB pipeline (<code>sql/01_clean_pipeline.sql</code>, Tab 2)", st["tbl_cell"]), Paragraph("<font color='#0D9488'><b>✓ Complete</b></font>", st["tbl_cell"])],
        [Paragraph("M2", st["tbl_cell"]), Paragraph("Unit economics waterfall, hour band × city &amp; 16-store drill-down (<code>sql/02_unit_economics.sql</code>, Tab 3)", st["tbl_cell"]), Paragraph("<font color='#0D9488'><b>✓ Complete</b></font>", st["tbl_cell"])],
        [Paragraph("M3", st["tbl_cell"]), Paragraph("All 12 questions + SQL in Answer Table (<code>sql/03_12_questions.sql</code>, Tab 6, Page 3)", st["tbl_cell"]), Paragraph("<font color='#0D9488'><b>✓ Complete</b></font>", st["tbl_cell"])],
        [Paragraph("M4", st["tbl_cell"]), Paragraph("Experiment SRM, placebo, CUPED, bootstrap CIs, novelty decay &amp; cohorts (<code>sql/04_experiment_readout.sql</code>, Tab 4)", st["tbl_cell"]), Paragraph("<font color='#0D9488'><b>✓ Complete</b></font>", st["tbl_cell"])],
        [Paragraph("M5", st["tbl_cell"]), Paragraph("Interactive Streamlit Dashboard w/ filters, drill-down, Trap Toggle &amp; Policy Simulator (<code>app.py</code>)", st["tbl_cell"]), Paragraph("<font color='#0D9488'><b>✓ Complete</b></font>", st["tbl_cell"])],
        [Paragraph("M6", st["tbl_cell"]), Paragraph("1-Page Boardroom CFO Memo (<code>reports/CFO_Memo_1Page.pdf</code>)", st["tbl_cell"]), Paragraph("<font color='#0D9488'><b>✓ Complete</b></font>", st["tbl_cell"])],
        [Paragraph("M7", st["tbl_cell"]), Paragraph("AI Judgment + Live Gen AI SQL Copilot w/ Automated Trap Guardrail (<code>src/ai_copilot.py</code>, Tab 7)", st["tbl_cell"]), Paragraph("<font color='#0D9488'><b>✓ Complete</b></font>", st["tbl_cell"])],
    ]
    t_chk = Table(chk_data, colWidths=[W * 0.08, W * 0.78, W * 0.14])
    t_chk.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(t_chk)

    if return_story:
        return story
    doc.build(story, onFirstPage=footer_cb("Full Analytical Report (M1–M7)"), onLaterPages=footer_cb("Full Analytical Report (M1–M7)"))
    print(f"✅ Built {out_path}")


def build_complete_report(summary: dict):
    """Single 6-page submission PDF: Page 1 = CFO Memo (M6), Pages 2–6 = Full Report (M1–M7)."""
    out_path = REPORTS_DIR / "Zippto_Night_Owl_Complete_Report.pdf"
    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=1.25 * cm,
        rightMargin=1.25 * cm,
        topMargin=0.9 * cm,
        bottomMargin=1.0 * cm,
    )
    W = A4[0] - doc.leftMargin - doc.rightMargin
    story = build_cfo_memo(summary, return_story=True)
    story.append(PageBreak())
    story.extend(build_full_report(summary, return_story=True, width_override=W))
    doc.build(
        story,
        onFirstPage=footer_cb("1-Page CFO Decision Memo (M6)"),
        onLaterPages=footer_cb("Zippto Night Owl — Complete Report (M1–M7)"),
    )
    print(f"✅ Built {out_path}")


def main():
    with open(MART_DIR / "results_summary.json", "r", encoding="utf-8") as f:
        summary = json.load(f)
    build_cfo_memo(summary)
    build_full_report(summary)
    build_complete_report(summary)


if __name__ == "__main__":
    main()
