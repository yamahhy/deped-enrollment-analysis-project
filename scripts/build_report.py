"""
build_report.py - builds reports/report.pdf (4-6 pages) from the pipeline's own outputs.

    python run_all.py                    # first: creates the tables, figures and quality files
    python scripts/build_report.py       # then: writes reports/report.pdf

Every number in the report is read from reports/tables/*.csv or reports/quality/*.csv (the one exception is the
BARMM same-schools figure, computed from data/processed/enrollment_clean.csv.gz), and the figures are the PNGs
from reports/figures/, so the report always matches the pipeline.
EDIT THE WORDING in the TEXT sections below to make the report yours, then rerun this script.
"""
import json
import sys
from datetime import date
from importlib.metadata import version
from pathlib import Path

import pandas as pd
from PIL import Image
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (Image as RLImage, KeepTogether, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

ROOT = Path(__file__).resolve().parents[1]
TABLES, QUALITY, FIGS = ROOT / "reports" / "tables", ROOT / "reports" / "quality", ROOT / "reports" / "figures"
OUT = ROOT / "reports" / "report.pdf"

AUTHOR = "Maha A. Hadje Ebrahim"
# Measured by YOU with `python scripts/scale_test.py --factor 10`. Update these if you rerun it.
SCALE_TEST = {"factor": 10, "rows": 3_620_230, "seconds": 214, "peak_gb": 7.1}

BLUE, GREY, LIGHT = colors.HexColor("#1f5fa8"), colors.HexColor("#5f6368"), colors.HexColor("#eef3fa")

# ------------------------------- numbers (all read from the pipeline outputs) -------------------------------
trend = pd.read_csv(TABLES / "trend.csv", index_col=0)
regions = pd.read_csv(TABLES / "regions.csv", index_col=0)
share = pd.read_csv(TABLES / "sector_share.csv", index_col=0)
active = pd.read_csv(TABLES / "active_schools.csv", index_col=0)
grades = pd.read_csv(TABLES / "grades.csv", index_col=0)
sex = pd.read_csv(TABLES / "sex.csv")
quality = pd.read_csv(QUALITY / "quality_by_year.csv", index_col=0)
manifest = json.loads((ROOT / "data" / "raw" / "snapshot_manifest.json").read_text())

years = list(trend.index)
first, last, prev = years[0], years[-1], years[-2]
peak = trend["all_schools"].idxmax()
M = lambda x: f"{x / 1e6:.1f}M"                       # noqa: E731
P = lambda x, d=1: f"{x:+.{d}f}%"                     # noqa: E731

allv, same = trend["all_schools"], trend["same_schools"]
peak_drop = (allv[last] / allv[peak] - 1) * 100
all_change = (allv[last] / allv[first] - 1) * 100
same_change = (same[last] / same[first] - 1) * 100
last_drop_students = allv[prev] - allv[last]

by_change = regions["pct_change"].sort_values()
decl = list(by_change.head(3).items())
grow = list(by_change.tail(3).items())[::-1]
single = regions[~regions.index.str.startswith("Visayas")]
visayas = regions[regions.index.str.startswith("Visayas")].iloc[0]
big_single = single["enroll_last"].idxmax()

priv_first, priv_last, priv_low_year = share.loc[first, "Private"], share.loc[last, "Private"], share["Private"].idxmin()
priv_low = share["Private"].min()
pub_last = share.loc[last, "Public"]
priv_sch_first, priv_sch_last = active.loc[first, "Private"], active.loc[last, "Private"]
pub_sch_first, pub_sch_last = active.loc[first, "Public"], active.loc[last, "Public"]

g_last = grades[last].drop("Non-graded")
g_top, g_bottom = g_last.idxmax(), g_last.idxmin()
cohort_start, cohort_end = grades.loc["Grade 4", first], grades.loc["Grade 9", last]

sx = sex[(sex["school_year"] == last)].set_index("level")["female_share_pct"]
sx_first = sex[(sex["school_year"] == first) & (sex["level"] == "All levels")]["female_share_pct"].iloc[0]
level_share = sx.drop("All levels")
lvl_hi, lvl_lo = level_share.idxmax(), level_share.idxmin()

n_blank_schools = int(quality.loc[last, "no_enrollment_reported"])
pct_blank = quality.loc[last, "pct_cells_missing_in_used_cols"]
avg_size = allv[prev] / quality.loc[prev, "schools_listed"]
blank_est = n_blank_schools * avg_size
zero_first, zero_prev = int(quality.loc[first, "zero_enrollment_schools"]), int(quality.loc[prev, "zero_enrollment_schools"])
zero_last = int(quality.loc[last, "zero_enrollment_schools"])
earlier_blank = int(quality.loc[years[:-1], "no_enrollment_reported"].sum())
jumps = int(quality["flag_big_jump"].sum())
ratio_flags = int(quality["flag_extreme_sex_ratio"].sum())
rows_total = int(quality["schools_listed"].sum())
panel = json.loads((TABLES / "summary.json").read_text())["panel_size"]    # schools present in all years
snapshot_date = manifest["snapshot_date"]
versions = {"Python": sys.version.split()[0], **{p: version(p.lower()) for p in ["pandas", "numpy", "matplotlib"]}}

# ------------------------------- styles and helpers -------------------------------
body = ParagraphStyle("body", fontName="Helvetica", fontSize=9.6, leading=13, alignment=TA_LEFT, spaceAfter=5)
bullet = ParagraphStyle("bullet", parent=body, leftIndent=12, bulletIndent=2, spaceAfter=2.5)
h1 = ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=13, leading=16, textColor=BLUE, spaceBefore=9, spaceAfter=4, keepWithNext=1)
h2 = ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=10.4, leading=13, spaceBefore=7, spaceAfter=3, keepWithNext=1)
caption = ParagraphStyle("caption", parent=body, fontSize=8, leading=10, textColor=GREY, spaceAfter=6)
title = ParagraphStyle("title", fontName="Helvetica-Bold", fontSize=19, leading=23, textColor=BLUE, spaceAfter=3)
subtitle = ParagraphStyle("subtitle", parent=body, fontSize=10.5, leading=14, textColor=GREY, spaceAfter=2)
box_text = ParagraphStyle("box", parent=body, fontSize=9.6, leading=13, leftIndent=10, bulletIndent=0, spaceAfter=3)


def P_(text, style=body):
    return Paragraph(text, style)


def bullets(items, style=bullet):
    return [Paragraph(t, style, bulletText="\u2022") for t in items]


def figure(name, width_in, caption_text):
    path = FIGS / name
    w, h = Image.open(path).size
    return KeepTogether([RLImage(str(path), width=width_in * inch, height=width_in * inch * h / w),
                         Spacer(1, 2), P_(caption_text, caption)])


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(GREY)
    canvas.drawString(0.85 * inch, 0.5 * inch, "Recorded school enrollment, SY 2020-21 to SY 2025-26  |  MDS202 Final Project")
    canvas.drawRightString(letter[0] - 0.85 * inch, 0.5 * inch, f"Page {doc.page}")
    canvas.restoreState()


# BARMM growth among the schools that are in BARMM in ALL six years (same rule as version 5 in scripts/barmm_check.py).
_clean = pd.read_csv(ROOT / "data" / "processed" / "enrollment_clean.csv.gz",
                     usecols=["school_id", "school_year", "region_consistent", "total_enrollment"], low_memory=False)
_barmm = _clean[_clean["region_consistent"] == "BARMM"]
_years_in_barmm = _barmm.groupby("school_id")["school_year"].nunique()
barmm_same_ids = _years_in_barmm[_years_in_barmm == len(years)].index
_same_totals = _barmm[_barmm["school_id"].isin(barmm_same_ids)].groupby("school_year")["total_enrollment"].sum()
barmm_same_change = (_same_totals[last] / _same_totals[first] - 1) * 100
barmm_note = (f" Part of BARMM's growth comes from schools that entered the records: among the {len(barmm_same_ids):,} schools "
              f"in BARMM in all six years, enrollment grew {P(barmm_same_change)}." if grow[0][0] == "BARMM" else "")
del _clean, _barmm

# ------------------------------- TEXT (edit the wording here) -------------------------------
story = [
    P_("Recorded School Enrollment in the Philippines, SY 2020-21 to SY 2025-26", title),
    P_("What DepEd's school-level records show, and what to verify before acting on them", subtitle),
    P_(f"Prepared for the DepEd central planning office by {AUTHOR} &nbsp;|&nbsp; MDS202 Final Project &nbsp;|&nbsp; {date.today():%d %B %Y}", subtitle),
    Spacer(1, 6),
]

bottom = Table([[[
    P_("<b>Bottom line</b>", box_text),
    *bullets([
        f"Total recorded enrollment peaked at <b>{M(allv[peak])}</b> in SY {peak} and has fallen every year since, to "
        f"<b>{M(allv[last])}</b> in SY {last} ({P(peak_drop)} from the peak). The same direction holds for the "
        f"{panel:,} schools present in all six years.",
        f"Change is uneven. Since SY {first}, <b>{grow[0][0]}</b> ({P(grow[0][1])}) and <b>{grow[1][0]}</b> ({P(grow[1][1])}) grew, while "
        f"<b>{decl[0][0]}</b> ({P(decl[0][1])}), <b>{decl[1][0]}</b> ({P(decl[1][1])}) and <b>{decl[2][0]}</b> ({P(decl[2][1])}) shrank most.",
        f"Private schools' share of enrollment rose from {priv_first:.1f}% to {priv_last:.1f}%, even though the number of private schools "
        f"with students fell from {priv_sch_first:,} to {priv_sch_last:,}.",
        "<b>Recommendation:</b> plan region by region, and verify the SY 2025-26 file before acting on it. "
        "These records show <i>what</i> changed, not <i>why</i>.",
    ], box_text),
]]], colWidths=[6.8 * inch])
bottom.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), LIGHT), ("BOX", (0, 0), (-1, -1), 0.6, BLUE),
                            ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                            ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
story += [bottom]

story += [
    P_("1. Context and decision", h1),
    P_("The DepEd central planning office has to decide where to focus limited planning attention (classrooms, teachers and budget "
       "reviews) when national enrollment is falling and regions are moving in different directions. This report summarizes what six "
       "school years of DepEd's own school-level records say about that, and how far the records can be trusted."),

    P_("2. Question", h1),
    P_(f"<b>Main question:</b> How has recorded enrollment changed from SY {first} to SY {last}, and where did the change concentrate?"),
    *bullets(["Sub-question 1: How does it differ by region?", "Sub-question 2: How does it differ by sector (public and private)?",
              "Sub-question 3: How is it spread across grade levels, and between male and female students?"]),

    P_("3. Data and method", h1),
    P_(f"<b>Data.</b> DepEd Machine-Ready Files, school-level enrollment: six yearly files, {rows_total:,} school-year records. "
       "Each row is one school in one school year (key: school ID + school year)."),
    P_("<b>Key cleaning decisions.</b>"),
    *bullets([
        "The six files were <b>stacked</b> (not merged), after standardizing labels that changed in SY 2025-26 (for example sector "
        "'SUCsLUCs' to 'SUC/LUC', True/False to Yes/No).",
        "<b>Totals</b> include the non-graded learners. A blank inside a level subtotal counts as 0, but a school that left every "
        "enrollment column blank keeps a <i>missing</i> total, not 0.",
        "<b>Zeros are kept</b> (a school may not offer a grade). Unusual values are <b>flagged, not deleted</b>.",
        "Regions VI, VII and NIR are combined, and Sulu and Cotabato City schools are kept in BARMM for all years, so regional trends "
        "compare the same schools. This is our adjustment, not an official classification.",
    ]),
    P_("<b>Method.</b> A script checks the cleaned data against explicit rules and stops if any fail. The data is loaded into a SQLite "
       "database, and SQL queries compute totals, percent changes, shares and ranks. A <b>same-schools check</b> repeats the national "
       f"trend for the {panel:,} schools present in all six years, so that schools entering or leaving the files cannot explain the trend. "
       "The <b>extension</b> is data-quality monitoring: each run produces a dated report that warns when coverage or missingness changes sharply."),
]

story += [
    P_("4. Findings", h1),
    P_(f"4.1 National enrollment peaked in SY {peak} and has declined every year since", h2),
    P_(f"Recorded enrollment rose {P(trend.loc[years[1], 'all_pct_change'])} in SY {years[1]}, then slowed to {P(trend.loc[years[2], 'all_pct_change'])}, "
       f"and fell in each later year ({P(trend.loc[years[3], 'all_pct_change'])}, {P(trend.loc[years[4], 'all_pct_change'])}, {P(trend.loc[last, 'all_pct_change'])}). "
       f"Compared with SY {first}, SY {last} is {P(all_change)} for all schools and {P(same_change)} for the same-schools group, so the decline "
       "is not an effect of schools entering or leaving the files."),
    figure("fig1_total_by_year.png", 5.2, f"Figure 1. Total recorded enrollment by school year. The y-axis does not start at zero. Source: DepEd Machine-Ready Files."),

    P_(f"4.2 The change is uneven: {grow[0][0]} grew while {decl[0][0]} and {decl[1][0]} shrank most", h2),
    P_(f"The combined Visayas group (Regions VI, VII and NIR) holds the largest share ({visayas['share_of_national_pct']:.1f}%) of recorded enrollment, "
       f"and {big_single} is the largest single region ({single.loc[big_single, 'share_of_national_pct']:.1f}%). Since SY {first}, "
       f"{grow[0][0]} ({P(grow[0][1])}), {grow[1][0]} ({P(grow[1][1])}) and {grow[2][0]} ({P(grow[2][1])}) grew, while "
       f"{decl[0][0]} ({P(decl[0][1])}), {decl[1][0]} ({P(decl[1][1])}) and {decl[2][0]} ({P(decl[2][1])}) shrank most." + barmm_note),
    figure("fig2_regions.png", 4.5, f"Figure 2. Recorded enrollment by region in SY {last}, with share of the national total and change since SY {first}. Orange: combined Visayas regions."),

    P_(f"4.3 Public schools hold {pub_last:.0f}% of enrollment; the private share rose from {priv_low:.1f}% (SY {priv_low_year}) to {priv_last:.1f}%", h2),
    P_(f"The private share was {priv_first:.1f}% in SY {first}, fell to {priv_low:.1f}% in SY {priv_low_year}, and then rose every year to {priv_last:.1f}%. "
       f"The number of private schools with students fell from {priv_sch_first:,} to {priv_sch_last:,}, while public schools with students rose from "
       f"{pub_sch_first:,} to {pub_sch_last:,}. The records show this pattern but not its reason (see Recommendation 3)."),
    figure("fig3_sectors.png", 6.6, "Figure 3. Enrollment by sector (left) and the private share of enrollment (right; its y-axis does not start at zero)."),

    P_(f"4.4 {g_top} is the largest regular grade and {g_bottom} the smallest in SY {last}", h2),
    P_(f"{g_top} has {g_last[g_top] / 1e6:.2f}M students and {g_bottom} {g_last[g_bottom] / 1e6:.2f}M. Reading Figure 5 diagonally, a group of students tends to keep its "
       f"size as it moves up one grade each year: the Grade 4 group of SY {first} ({grades.loc['Grade 4', first] / 1e6:.2f}M) shows up as {cohort_end / 1e6:.2f}M in Grade 9 "
       f"five years later, in SY {last}. This is an observation from six years of records, not a forecast."),
    figure("fig4_grades_latest.png", 5.4, f"Figure 4. Students by grade, SY {last}. Non-graded: non-graded elementary and junior high learners."),
    figure("fig5_grade_heatmap.png", 3.7, "Figure 5. Students by grade (rows) and school year (columns), in millions. Non-graded not shown."),

    P_(f"4.5 Female students are {sx['All levels']:.1f}% of recorded enrollment; the share is highest in {lvl_hi} ({level_share[lvl_hi]:.1f}%)", h2),
    P_(f"The female share was {sx_first:.1f}% in SY {first} and {sx['All levels']:.1f}% in SY {last}. By level it ranges from {level_share[lvl_lo]:.1f}% "
       f"({lvl_lo}) to {level_share[lvl_hi]:.1f}% ({lvl_hi}). The differences are small, and the files only record male and female counts."),
    figure("fig6_male_female.png", 6.6, "Figure 6. Male and female students by level (left) and female share of enrollment, first and last year (right; its y-axis does not start at zero)."),
]

story += [
    P_("5. Limitations and ethics", h1),
    *bullets([
        "<b>Records, not the population.</b> These are enrollment counts as reported by schools. Reporting and coverage can change between years, "
        "and the counts do not measure access, quality, dropout or the cause of any change.",
        f"<b>SY {last} is built differently.</b> The file adds new Strengthened SHS columns, and about {pct_blank:.0f}% of its enrollment cells are blank. "
        f"Schools with a total of exactly zero were {zero_first} in SY {first} and {zero_prev} in SY {prev}, but {zero_last} in SY {last}, while "
        f"{n_blank_schools} schools report nothing at all; this suggests zeros are now written as blanks. Those {n_blank_schools} schools, if average-sized, would be about "
        f"{blank_est / 1000:.0f},000 students, far less than the {last_drop_students / 1e6:.2f}M drop from SY {prev} to SY {last}, but the blanks should still be confirmed with DepEd."
        + (" No school reported nothing in the earlier years." if earlier_blank == 0 else ""),
        f"<b>School IDs can change.</b> The same-schools check follows {panel:,} schools whose ID stayed constant; schools that merged or changed ID drop out of it.",
        f"<b>Adjustments and flags.</b> The combined Visayas group and the BARMM adjustments are ours. {jumps} school-years (enrollment changed 3x or more) and "
        f"{ratio_flags} (one sex over 95%) are flagged and kept. Schools abroad (PSO) are not shown in the regional chart.",
        "<b>Fairness.</b> Large regions dominate totals, so regional comparisons here use percent change and share, not size alone; "
        "small regions can shift a lot without moving the national picture.",
        "<b>Privacy and licence.</b> The data are school-level counts, with no individual students. The raw snapshot is included in data/raw/ so the results can be reproduced; "
        "anyone redistributing it or derived data should follow the terms on the DepEd Machine-Ready Files portal.",
    ]),

    P_("6. Recommendation", h1),
    P_("Treat the national decline and the regional differences as a <b>credible signal</b> that is worth acting on carefully, not as settled fact.", body),
    *[Paragraph(t, bullet, bulletText=f"{i}.") for i, t in enumerate([
        f"<b>Verify first.</b> Reconcile the SY {last} totals with DepEd's other enrollment sources, and confirm whether the {n_blank_schools} blank schools and "
        f"the blank-for-zero pattern are expected. <i>Confidence: high that this step is needed.</i>",
        f"<b>Plan by region.</b> Start reviews where change is largest: {decl[0][0]}, {decl[1][0]} and {decl[2][0]} (declines) and {grow[0][0]} and {grow[1][0]} (growth). "
        "A single national rule would fit none of them. <i>Confidence: medium; the direction is consistent across the checks, but regional boundaries have changed over time.</i>",
        "<b>Investigate the private-sector shift.</b> Find out whether it reflects learners moving, school closures or mergers, or reclassification, using other school-level sources. "
        "<i>Confidence: low on causes; the records cannot say.</i>",
        "<b>Use grade sizes as a first planning aid.</b> Current grade sizes give a rough view of the grades ahead (Figure 5); update it when each new file is released.",
        "<b>Keep the data-quality report running</b> on every new release, so that structural changes like SY 2025-26 are caught on arrival.",
    ], start=1)],
    P_("<b>Overall confidence: medium.</b> The national and regional direction is consistent across checks; the causes are unknown, and SY 2025-26 differs in structure.", body),

    P_("7. Reproducibility statement", h1),
    P_("The whole analysis is rebuilt from the raw files with <font face='Courier'>python run_all.py</font> (acquire, clean and validate, quality report, database, "
       "SQL analysis, figures); this report is built with <font face='Courier'>python scripts/build_report.py</font>. The README lists the steps, and the raw files are only read, never changed."),
    *bullets([
        f"<b>Data snapshot:</b> read on {snapshot_date}; file names, sizes and SHA-256 hashes are in <font face='Courier'>data/raw/snapshot_manifest.json</font>.",
        "<b>Software:</b> " + ", ".join(f"{k} {v}" for k, v in versions.items()) + ".",
        "<b>Checks:</b> automated pytest tests cover the cleaning rules, validation, SQL tables, quality warnings and figures, and the pipeline passes a fresh-run test.",
        f"<b>Scale test:</b> on {SCALE_TEST['factor']}x the data ({SCALE_TEST['rows']:,} rows) the full pipeline ran in {SCALE_TEST['seconds']} seconds with a peak of "
        f"{SCALE_TEST['peak_gb']} GB of memory, and every total scaled exactly.",
    ]),
]

OUT.parent.mkdir(parents=True, exist_ok=True)
doc = SimpleDocTemplate(str(OUT), pagesize=letter, leftMargin=0.85 * inch, rightMargin=0.85 * inch,
                        topMargin=0.7 * inch, bottomMargin=0.8 * inch,
                        title="Recorded School Enrollment in the Philippines, SY 2020-21 to SY 2025-26", author=AUTHOR)
doc.build(story, onFirstPage=footer, onLaterPages=footer)
print("wrote", OUT)
