from __future__ import annotations

from dataclasses import dataclass

import matplotlib as mpl
import matplotlib.pyplot as plt


@dataclass(frozen=True)
class FigurePalette:
    ewr_primary: str = "#12324A"
    ewr_secondary: str = "#567C8F"
    benchmark: str = "#626B76"
    accent: str = "#C27D38"
    accept: str = "#126B5A"
    reroute: str = "#B07A2B"
    kill: str = "#9D3B35"
    unidentified: str = "#73717D"
    grid: str = "#E4E8ED"
    spine: str = "#AEB8C2"
    text: str = "#111827"
    muted: str = "#687080"
    matrix_low: str = "#F5F7F8"
    matrix_mid: str = "#9FB8CA"
    matrix_high: str = "#16344F"
    heat_neutral: str = "#F6F7F8"


PALETTE = FigurePalette()


def apply_style() -> None:
    mpl.rcParams.update(
        {
            "figure.dpi": 160,
            "savefig.dpi": 320,
            "savefig.bbox": None,
            "savefig.facecolor": "white",
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "font.family": "DejaVu Sans",
            "font.sans-serif": ["DejaVu Sans"],
            "font.serif": ["DejaVu Serif", "STIXGeneral"],
            "mathtext.fontset": "stix",
            "axes.edgecolor": PALETTE.spine,
            "axes.labelcolor": PALETTE.text,
            "axes.titlecolor": PALETTE.text,
            "axes.titlesize": 10.2,
            "axes.labelsize": 8.6,
            "axes.linewidth": 0.75,
            "xtick.color": PALETTE.muted,
            "ytick.color": PALETTE.muted,
            "xtick.labelsize": 7.6,
            "ytick.labelsize": 7.6,
            "xtick.major.size": 2.5,
            "ytick.major.size": 2.5,
            "xtick.major.width": 0.65,
            "ytick.major.width": 0.65,
            "grid.color": PALETTE.grid,
            "grid.linewidth": 0.55,
            "grid.alpha": 0.7,
            "legend.frameon": False,
            "legend.fontsize": 8,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
        }
    )


def figure_title(fig: plt.Figure, title: str, subtitle: str | None = None) -> None:
    fig.text(
        0.055,
        0.965,
        title,
        ha="left",
        va="top",
        fontsize=14.2,
        fontweight="semibold",
        color=PALETTE.text,
        family="DejaVu Serif",
    )
    if subtitle:
        fig.text(0.055, 0.925, subtitle, ha="left", va="top", fontsize=8.3, color=PALETTE.muted)


def panel_label(ax: plt.Axes, label: str, title: str | None = None) -> None:
    ax.text(
        -0.015,
        1.035,
        label,
        transform=ax.transAxes,
        fontsize=9.5,
        fontweight="bold",
        color=PALETTE.text,
        ha="right",
        va="bottom",
    )
    if title:
        ax.set_title(title, loc="left", pad=10, fontsize=10, fontweight="semibold")


def clean_axis(ax: plt.Axes, *, grid_y: bool = False, grid_x: bool = False) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(PALETTE.spine)
    ax.spines["bottom"].set_color(PALETTE.spine)
    ax.grid(False)
    ax.tick_params(width=0.65, length=2.5)
    if grid_y:
        ax.yaxis.grid(True)
    if grid_x:
        ax.xaxis.grid(True)


def status_color(status: str) -> str:
    if status == "ACCEPT":
        return PALETTE.accept
    if status == "REROUTE":
        return PALETTE.reroute
    if status == "KILL":
        return PALETTE.kill
    return PALETTE.unidentified
