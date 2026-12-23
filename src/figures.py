"""
figures.py - the final figures for the report (at most 6, as the guide requires).
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")                    
import matplotlib.pyplot as plt              
import matplotlib.ticker as mtick         
import numpy as np                           

ROOT = Path(__file__).resolve().parents[1]
FIG_DIR = ROOT / "reports" / "figures"
MAX_FIGURES = 6                              # course rule

BLUE, ORANGE, GREY, GREEN, PURPLE = "#1f5fa8", "#e07b00", "#9aa0a6", "#2a9d8f", "#8e44ad"
SECTOR_COLORS = {"Public": BLUE, "Private": ORANGE, "SUC/LUC": GREEN, "PSO": GREY}
SOURCE = "Source: DepEd Machine-Ready Files, SY 2020-21 to 2025-26 (cleaned by src/clean.py)"

plt.rcParams.update({
    "figure.dpi": 110, "axes.spines.top": False, "axes.spines.right": False,
    "axes.titleweight": "bold", "axes.titlesize": 13, "axes.grid": True, "axes.grid.axis": "y",
    "grid.color": "#e5e5e5", "axes.axisbelow": True,
})

def to_millions(x, pos=None):
    """Axis formatter: 1500000 becomes '1.5M'."""
    return f"{x / 1e6:.1f}M"


def _save(fig, name, out_dir):
    """Save the figure as a PNG in out_dir, close it, and return the file path."""
    path = Path(out_dir) / name
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return path


def _note(fig, text, y=-0.03):
    """Add a small grey note line (source, y-axis remarks) under the figure."""
    fig.text(0.01, y, text, fontsize=8, color=GREY)


# --------------------------------------------------------------------------
def fig_total_by_year(results, out_dir):
    """Figure 1: total recorded enrollment by year, all schools and the same-schools group."""
    trend, panel_size = results["trend"], results["panel_size"]
    peak = trend["all_schools"].idxmax()
    after = trend["all_pct_change"].loc[trend.index > peak]
    title = (f"Recorded enrollment peaked in SY {peak}, then declined every year after"
             if len(after) and (after < 0).all()
             else f"Recorded enrollment peaked in SY {peak} at {trend.loc[peak, 'all_schools'] / 1e6:.1f}M")

    fig, ax = plt.subplots(figsize=(9, 5.2))
    ax.plot(trend.index, trend["all_schools"], marker="o", linewidth=2.5, color=BLUE, label="All schools")
    ax.plot(trend.index, trend["same_schools"], marker="o", linewidth=2, linestyle="--", color=ORANGE,
            label=f"Same {panel_size:,} schools (present in all {len(trend)} years)")
    for x, v in trend["all_schools"].items():
        ax.annotate(f"{v / 1e6:.1f}M", (x, v), textcoords="offset points", xytext=(0, 10),
                    ha="center", color=BLUE, fontsize=10, fontweight="bold")
    for x, v in trend["same_schools"].items():
        ax.annotate(f"{v / 1e6:.1f}M", (x, v), textcoords="offset points", xytext=(0, -19), ha="center",
                    color=ORANGE, fontsize=9, bbox=dict(facecolor="white", edgecolor="none", pad=1, alpha=0.85))
    labels = [f"{y}\n{p:+.1f}%" if not np.isnan(p) else f"{y}\n(start)"
              for y, p in trend["all_pct_change"].items()]
    ax.set_xticks(range(len(trend)))
    ax.set_xticklabels(labels)
    low = min(trend["all_schools"].min(), trend["same_schools"].min())
    ax.set_ylim(np.floor(low * 0.95 / 5e5) * 5e5, trend["all_schools"].max() * 1.04)
    ax.yaxis.set_major_formatter(mtick.FuncFormatter(to_millions))
    ax.set_ylabel("Students enrolled")
    ax.set_title(title)
    ax.legend(loc="lower left", frameon=False)
    _note(fig, "Note: y-axis does not start at zero. % under each year = change vs previous year (all schools).\n" + SOURCE)
    return _save(fig, "fig1_total_by_year.png", out_dir)


def fig_regions(results, out_dir):
    """Figure 2: enrollment by region in the latest year, labelled with share and change since the first year."""
    reg, first, last = results["regions"], results["first"], results["last"]
    single = reg[~reg.index.str.startswith("Visayas")]            # the combined bar is not one region
    biggest = single["enroll_last"].idxmax()
    fast, drop = reg["pct_change"].idxmax(), reg["pct_change"].idxmin()
    title = (f"{biggest} is the largest single region ({single.loc[biggest, 'share_of_national_pct']:.1f}% of recorded enrollment)\n"
             f"{fast} grew most ({reg.loc[fast, 'pct_change']:+.1f}%) and {drop} shrank most "
             f"({reg.loc[drop, 'pct_change']:+.1f}%) since SY {first}")

    data = reg.sort_values("enroll_last")
    colors = [ORANGE if name.startswith("Visayas") else BLUE for name in data.index]
    fig, ax = plt.subplots(figsize=(9.5, 6.8))
    bars = ax.barh(data.index, data["enroll_last"], color=colors)
    for bar, (_, row) in zip(bars, data.iterrows()):
        ax.text(bar.get_width() + 25000, bar.get_y() + bar.get_height() / 2,
                f"{bar.get_width() / 1e6:.2f}M  ({row['share_of_national_pct']:.1f}%, {row['pct_change']:+.1f}%)",
                va="center", fontsize=9)
    ax.set_xlim(0, data["enroll_last"].max() * 1.35)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", visible=True)
    ax.xaxis.set_major_formatter(mtick.FuncFormatter(to_millions))
    ax.set_xlabel(f"Students enrolled, SY {last}")
    ax.set_title(title, fontsize=12)
    _note(fig, f"Labels: enrollment (share of national total, change since SY {first}). Orange = Regions VI + VII + NIR "
               "combined to keep trends fair.\nregion_consistent is our adjustment, not an official classification. "
               "PSO (schools abroad) not shown.   " + SOURCE)
    return _save(fig, "fig2_regions.png", out_dir)


def fig_sectors(results, out_dir):
    """Figure 3: enrollment by sector (stacked bars) and the private share over time."""
    enroll, share, first, last = results["sector_enroll"], results["sector_share"], results["first"], results["last"]
    private = share["Private"]
    low_year = private.idxmin()

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5), gridspec_kw={"width_ratios": [1.2, 1]})
    enroll.plot(kind="bar", stacked=True, ax=ax1, color=[SECTOR_COLORS[c] for c in enroll.columns], width=0.7)
    ax1.yaxis.set_major_formatter(mtick.FuncFormatter(to_millions))
    ax1.set_xlabel("")
    ax1.set_ylabel("Students enrolled")
    ax1.set_title("Enrollment by sector")
    ax1.tick_params(axis="x", rotation=0)
    ax1.grid(axis="x", visible=False)
    ax1.legend(frameon=False, ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.1), fontsize=9)

    ax2.plot(private.index, private.values, marker="o", linewidth=2.5, color=ORANGE)
    for x, v in private.items():
        ax2.annotate(f"{v:.1f}%", (x, v), textcoords="offset points", xytext=(0, -18 if x == low_year else 9),
                     ha="center", fontsize=9, color=ORANGE, fontweight="bold")
    ax2.set_ylim(np.floor(private.min() - 1.5), np.ceil(private.max() + 1.5))
    ax2.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    ax2.set_title("Private schools' share of enrollment")
    ax2.tick_params(axis="x", rotation=30)
    ax2.margins(x=0.08)

    public_last = share.loc[last, "Public"]
    fig.suptitle(f"Public schools hold {public_last:.0f}% of enrollment; the private share rose from "
                 f"{private[low_year]:.1f}% (SY {low_year}) to {private[last]:.1f}% (SY {last})",
                 fontsize=13, fontweight="bold", y=1.02)
    _note(fig, "Note: right panel y-axis does not start at zero. Sector labels as reported by DepEd "
               "(SUCsLUCs standardized to SUC/LUC).\n" + SOURCE, y=-0.09)
    plt.tight_layout()
    return _save(fig, "fig3_sectors.png", out_dir)


def _level_of(grade):
    """Group label for a grade, for example 'Grade 8' becomes 'Junior High (G7-G10)'."""
    if grade in ("Kinder", "Non-graded"):
        return grade
    n = int(grade.split()[1])
    return "Elementary (G1-G6)" if n <= 6 else "Junior High (G7-G10)" if n <= 10 else "Senior High (G11-G12)"


def fig_grades_latest(results, out_dir):
    """Figure 4: students by grade in the latest school year."""
    grades, last = results["grades"], results["last"]
    latest = grades[last]
    regular = latest.drop("Non-graded", errors="ignore")
    top, bottom = regular.idxmax(), regular.idxmin()
    title = (f"{top} has the most students ({regular[top] / 1e6:.2f}M) and {bottom} the fewest "
             f"({regular[bottom] / 1e6:.2f}M) among regular grades, SY {last}")
    level_colors = {"Kinder": GREEN, "Elementary (G1-G6)": BLUE, "Junior High (G7-G10)": ORANGE,
                    "Senior High (G11-G12)": PURPLE, "Non-graded": GREY}

    fig, ax = plt.subplots(figsize=(11, 5.4))
    bars = ax.bar(latest.index, latest.values, color=[level_colors[_level_of(g)] for g in latest.index])
    for bar in bars:
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 25000,
                f"{bar.get_height() / 1e6:.2f}M", ha="center", fontsize=8.5)
    ax.yaxis.set_major_formatter(mtick.FuncFormatter(to_millions))
    ax.set_ylabel("Students enrolled")
    ax.set_ylim(0, latest.max() * 1.12)
    ax.tick_params(axis="x", rotation=40)
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in level_colors.values()]
    ax.legend(handles, level_colors.keys(), frameon=False, ncol=5, loc="lower center",
              bbox_to_anchor=(0.5, 1.0), fontsize=9)
    ax.set_title(title, pad=34, fontsize=12)
    _note(fig, "Non-graded = non-graded elementary and junior high learners. Grade 11 includes the Strengthened SHS "
               "tracks.\n" + SOURCE, y=-0.07)
    return _save(fig, "fig4_grades_latest.png", out_dir)


def fig_grade_heatmap(results, out_dir):
    """Figure 5: students by grade and school year, in millions (heatmap)."""
    table = results["grades"].drop(index="Non-graded", errors="ignore") / 1e6
    years = list(table.columns)
    fig, ax = plt.subplots(figsize=(8, 6.2))
    im = ax.imshow(table.values, cmap="Blues", aspect="auto")
    ax.set_xticks(range(len(years)))
    ax.set_xticklabels(years)
    ax.set_yticks(range(len(table)))
    ax.set_yticklabels(table.index)
    ax.grid(False)
    mid = (table.values.min() + table.values.max()) / 2
    for i in range(table.shape[0]):
        for j in range(table.shape[1]):
            v = table.values[i, j]
            ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=8.5,
                    color="white" if v > mid else "black")
    fig.colorbar(im, ax=ax, label="Students (millions)")
    ax.set_title("Larger and smaller cohorts move down the table one grade per year\n"
                 "(a grade's change is mostly a different group of students)", fontsize=11)
    _note(fig, "Non-graded not shown (about 0.1M). " + SOURCE, y=0.0)
    return _save(fig, "fig5_grade_heatmap.png", out_dir)


def fig_male_female(results, out_dir):
    """Figure 6: male and female students by level, and the female share in the first and last year."""
    sex, first, last = results["sex"], results["first"], results["last"]
    names = ["Kinder", "Elementary", "Junior High", "Senior High"]
    last_rows = sex[(sex["school_year"] == last) & sex["level"].isin(names)].set_index("level").loc[names]
    share_first = sex[(sex["school_year"] == first) & sex["level"].isin(names)].set_index("level").loc[names, "female_share_pct"]
    share_last = last_rows["female_share_pct"]
    overall = sex[(sex["school_year"] == last) & (sex["level"] == "All levels")]["female_share_pct"].iloc[0]
    top_level = share_last.idxmax()

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))
    x, w = np.arange(len(names)), 0.4
    ax1.bar(x - w / 2, last_rows["male"], w, color=BLUE, label="Male")
    ax1.bar(x + w / 2, last_rows["female"], w, color=ORANGE, label="Female")
    ax1.set_xticks(x)
    ax1.set_xticklabels(names)
    ax1.yaxis.set_major_formatter(mtick.FuncFormatter(to_millions))
    ax1.set_ylabel("Students enrolled")
    ax1.set_title(f"Male and female students by level, SY {last}")
    ax1.legend(frameon=False)

    ax2.bar(x - w / 2, share_first, w, color=GREY, label=f"SY {first}")
    ax2.bar(x + w / 2, share_last, w, color=ORANGE, label=f"SY {last}")
    lo = np.floor(min(np.nanmin(share_first), np.nanmin(share_last), 50) - 2)
    hi = np.ceil(max(np.nanmax(share_first), np.nanmax(share_last), 50) + 2)
    for i in range(len(names)):
        ax2.text(i - w / 2, share_first.iloc[i] - 0.3, f"{share_first.iloc[i]:.1f}", ha="center", va="top",
                 fontsize=9, color="white", fontweight="bold")
        ax2.text(i + w / 2, share_last.iloc[i] - 0.3, f"{share_last.iloc[i]:.1f}", ha="center", va="top",
                 fontsize=9, color="white", fontweight="bold")
    ax2.axhline(50, color="black", linestyle="--", linewidth=1)
    ax2.text(-0.45, 50.2, "50% = equal split", ha="left", fontsize=8)
    ax2.set_xticks(x)
    ax2.set_xticklabels(names)
    ax2.set_ylim(lo, hi)
    ax2.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    ax2.set_title("Female share of enrollment")
    ax2.legend(frameon=False, loc="upper left")

    fig.suptitle(f"Female students were {overall:.1f}% of recorded enrollment in SY {last}; "
                 f"the highest share is in {top_level}", fontsize=13, fontweight="bold", y=1.02)
    _note(fig, "Note: right panel y-axis does not start at zero. Shares use the male/female columns of the DepEd "
               "files (binary categories only).\n" + SOURCE, y=-0.04)
    plt.tight_layout()
    return _save(fig, "fig6_male_female.png", out_dir)


FIGURES = [fig_total_by_year, fig_regions, fig_sectors, fig_grades_latest, fig_grade_heatmap, fig_male_female]


def make_all(results, out_dir=FIG_DIR):
    """Draw every figure from the analysis tables. Returns the list of saved paths."""
    assert len(FIGURES) <= MAX_FIGURES, "the course allows at most 6 final figures"
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    return [make(results, out_dir) for make in FIGURES]
