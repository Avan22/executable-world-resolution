from __future__ import annotations

from dataclasses import dataclass
from textwrap import fill
from typing import Callable

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap, ListedColormap, PowerNorm
from matplotlib.ticker import FuncFormatter, MaxNLocator

from ewr.figures.captions import CAPTIONS
from ewr.figures.style import PALETTE, apply_style, clean_axis, figure_title, panel_label, status_color
from ewr.figures.transforms import (
    LoadedStudy,
    context_by_snapshot,
    matrix_values,
    ordered_contexts,
    pair_contexts,
    world_display_labels,
)


@dataclass(frozen=True)
class FigureSpec:
    key: str
    number: str
    title: str
    section: str
    size: tuple[float, float]
    render: Callable[[LoadedStudy], plt.Figure]


def build_registry() -> tuple[FigureSpec, ...]:
    return (
        FigureSpec("figure_01_object", "Figure 1", "The EWR Object", "main", (14, 10), figure_01_object),
        FigureSpec("figure_02_flagship", "Figure 2", "Flagship Matched-Date Plate", "main", (18, 11), figure_02_flagship),
        FigureSpec("figure_03_decision_consequence", "Figure 3", "Decision Consequence of EWR", "main", (14, 10), figure_03_decision_consequence),
        FigureSpec("figure_04_benchmark_defeat", "Figure 4", "Benchmark Defeat", "main", (14, 10), figure_04_benchmark_defeat),
        FigureSpec("figure_05_contamination", "Figure 5", "Contamination Control Inside the Feasible Set", "main", (14, 10), figure_05_contamination),
        FigureSpec("figure_06_stress", "Figure 6", "Stress Coarsening Without Contract Loss", "main", (14, 9), figure_06_stress),
        FigureSpec("figure_07_stability", "Figure 7", "Atlas Stability and Identification", "main", (14, 10), figure_07_stability),
        FigureSpec("figure_08_governance", "Figure 8", "Institutional Governance Surface", "main", (14, 10), figure_08_governance),
        FigureSpec("figure_a1_matrix_library", "Appendix Figure A1", "Full Pairwise Matrix Library", "appendix", (15, 11), figure_a1_matrix_library),
        FigureSpec("figure_a2_partition_atlas", "Appendix Figure A2", "Budget Partition Atlas", "appendix", (15, 11), figure_a2_partition_atlas),
        FigureSpec("figure_a3_matched_gallery", "Appendix Figure A3", "Matched-Date Gallery", "appendix", (14, 9), figure_a3_matched_gallery),
        FigureSpec("figure_a4_menu_expansion", "Appendix Figure A4", "Menu Expansion Value", "appendix", (15, 11), figure_a4_menu_expansion),
        FigureSpec("figure_a5_failure_rules", "Appendix Figure A5", "Falsification and Failure Rules", "appendix", (14, 9), figure_a5_failure_rules),
        FigureSpec("figure_a6_lineage", "Appendix Figure A6", "Public Source Lineage and Validation", "appendix", (14, 9), figure_a6_lineage),
        FigureSpec("figure_a7_memo_book", "Appendix Figure A7", "Memo Appendix Set", "appendix", (15, 11), figure_a7_memo_book),
    )


def figure_01_object(study: LoadedStudy) -> plt.Figure:
    apply_style()
    snapshot = pair_contexts(study)[1]
    fig = plt.figure(figsize=(14, 10))
    gs = fig.add_gridspec(2, 2, left=0.08, right=0.96, top=0.86, bottom=0.14, hspace=0.46, wspace=0.32)
    figure_title(fig, "Figure 1. The EWR Object", "One representative stressed snapshot from the synthetic public-study build.")

    ax_a = fig.add_subplot(gs[0, 0])
    ax_b = fig.add_subplot(gs[0, 1])
    ax_c = fig.add_subplot(gs[1, 0])
    ax_d = fig.add_subplot(gs[1, 1])

    panel_label(ax_a, "A", "Production Hierarchy")
    ax_a.axis("off")
    hierarchy = "\n".join(
        [
            r"$\kappa_{t,H}(\omega,\omega') \rightarrow K_{t,H} \rightarrow G_{t,H}(z)$",
            r"$\rightarrow \Pi_{t,H}(B) \rightarrow$ thesis gates $\rightarrow$ memo",
            "",
            "Outputs on this date:",
            f"• instruments: {len(snapshot.menu.instruments)}",
            f"• worlds: {len(snapshot.snapshot_bundle.pairwise.world_ids)}",
            f"• budgets: {len(snapshot.snapshot_bundle.partition.budgets)}",
            f"• tensor identified: {snapshot.snapshot_bundle.tensor.identified}",
            f"• memo headline: {snapshot.memo.headline}",
        ]
    )
    ax_a.text(0.0, 1.0, hierarchy, ha="left", va="top", fontsize=11, color=PALETTE.text, linespacing=1.6)

    panel_label(ax_b, "B", "Pairwise Capital Separation Matrix")
    _plot_pairwise_matrix(ax_b, snapshot.snapshot_bundle.pairwise)

    panel_label(ax_c, "C", "Budget-Indexed Executable Partition")
    _plot_partition(ax_c, snapshot.snapshot_bundle.partition, snapshot.snapshot_bundle.pairwise.world_ids)

    panel_label(ax_d, "D", "Canonical Thesis Gate Strip")
    _plot_thesis_strip(ax_d, snapshot.snapshot_bundle.thesis_records)

    _caption(fig, CAPTIONS["figure_01_object"](study))
    return fig


def figure_02_flagship(study: LoadedStudy) -> plt.Figure:
    apply_style()
    left, right = pair_contexts(study, study.best_pair)
    fig = plt.figure(figsize=(18, 11))
    gs = fig.add_gridspec(
        3,
        4,
        left=0.055,
        right=0.985,
        top=0.875,
        bottom=0.12,
        hspace=0.72,
        wspace=0.52,
        height_ratios=[1.05, 1.05, 0.36],
        width_ratios=[1.05, 1.0, 1.0, 1.02],
    )
    figure_title(
        fig,
        "Figure 2. Flagship Same-Menu / Same-Rank / Different-EWR Plate",
        f"Matched pair: {left.snapshot_bundle.snapshot_id} vs {right.snapshot_bundle.snapshot_id}; persisted computations are unchanged, only the rendered evidence plate is regenerated.",
    )

    ax_a = fig.add_subplot(gs[0, 0])
    panel_label(ax_a, "A", "Menu and Rank Parity")
    _plot_menu_parity(ax_a, left, right)

    sub_b = gs[0, 1:3].subgridspec(1, 2, wspace=0.18)
    ax_b1 = fig.add_subplot(sub_b[0, 0])
    ax_b2 = fig.add_subplot(sub_b[0, 1])
    panel_label(ax_b1, "B")
    vmax = np.nanmax([matrix_values(left.snapshot_bundle.pairwise.values), matrix_values(right.snapshot_bundle.pairwise.values)])
    _plot_pairwise_matrix(ax_b1, left.snapshot_bundle.pairwise, vmax=vmax, title=left.snapshot_bundle.snapshot_id, show_colorbar=False)
    _plot_pairwise_matrix(ax_b2, right.snapshot_bundle.pairwise, vmax=vmax, title=right.snapshot_bundle.snapshot_id)

    sub_c = gs[0, 3].subgridspec(2, 1, hspace=0.42)
    ax_c1 = fig.add_subplot(sub_c[0, 0])
    ax_c2 = fig.add_subplot(sub_c[1, 0])
    panel_label(ax_c1, "C")
    _plot_partition(ax_c1, left.snapshot_bundle.partition, left.snapshot_bundle.pairwise.world_ids, title=left.snapshot_bundle.snapshot_id)
    _plot_partition(ax_c2, right.snapshot_bundle.partition, right.snapshot_bundle.pairwise.world_ids, title=right.snapshot_bundle.snapshot_id)

    ax_d = fig.add_subplot(gs[1, 0])
    panel_label(ax_d, "D", "Tensor Eigen-Spectrum")
    _plot_spectrum(ax_d, left, right)

    ax_e = fig.add_subplot(gs[1, 1:3])
    panel_label(ax_e, "E", "Thesis Gate Comparison")
    _plot_thesis_strip(
        ax_e,
        left.snapshot_bundle.thesis_records,
        right.snapshot_bundle.thesis_records,
        column_labels=(left.snapshot_bundle.snapshot_id, right.snapshot_bundle.snapshot_id),
    )

    ax_f = fig.add_subplot(gs[1, 3])
    panel_label(ax_f, "F", "Realized Contamination Outcomes")
    _plot_forward_contamination_compare(ax_f, study, left.snapshot_bundle.snapshot_id, right.snapshot_bundle.snapshot_id)

    ax_g = fig.add_subplot(gs[2, :])
    panel_label(ax_g, "G", "Matched-Pair Evidence Ledger")
    _plot_flagship_ledger(ax_g, study)

    _caption(fig, CAPTIONS["figure_02_flagship"](study))
    return fig


def figure_03_decision_consequence(study: LoadedStudy) -> plt.Figure:
    apply_style()
    left, right = pair_contexts(study, study.best_pair)
    fig = plt.figure(figsize=(14, 10))
    gs = fig.add_gridspec(2, 2, left=0.08, right=0.96, top=0.86, bottom=0.16, hspace=0.48, wspace=0.34)
    figure_title(fig, "Figure 3. Decision Consequence of EWR", f"Best matched pair: {left.snapshot_bundle.snapshot_id} vs {right.snapshot_bundle.snapshot_id}")

    ax_a = fig.add_subplot(gs[0, 0])
    panel_label(ax_a, "A", "Capital-to-Isolation by Thesis")
    thesis_ids = list(left.snapshot_bundle.thesis_records.keys())
    x = np.array([left.snapshot_bundle.thesis_records[t].decision.minimum_capital_to_isolation or np.nan for t in thesis_ids], dtype=float)
    y = np.array([right.snapshot_bundle.thesis_records[t].decision.minimum_capital_to_isolation or np.nan for t in thesis_ids], dtype=float)
    colors = [status_color(right.snapshot_bundle.thesis_records[t].decision.status.value) for t in thesis_ids]
    ax_a.scatter(x, y, s=140, c=colors, edgecolor="white", linewidth=1.2)
    lim = max(np.nanmax(x), np.nanmax(y)) * 1.08
    ax_a.plot([0, lim], [0, lim], linestyle="--", color=PALETTE.muted, linewidth=1.0)
    for xi, yi, thesis_id in zip(x, y, thesis_ids, strict=True):
        ax_a.text(xi, yi, thesis_id.split("_")[0], fontsize=7.5, color=PALETTE.text, ha="left", va="bottom")
    ax_a.set_xlabel(left.snapshot_bundle.snapshot_id)
    ax_a.set_ylabel(right.snapshot_bundle.snapshot_id)
    clean_axis(ax_a, grid_x=True, grid_y=True)

    ax_b = fig.add_subplot(gs[0, 1])
    panel_label(ax_b, "B", "State Transition Matrix")
    _plot_transition_matrix(ax_b, study)

    ax_c = fig.add_subplot(gs[1, :])
    panel_label(ax_c, "C", "Realized Cleanliness by Snapshot")
    _plot_forward_snapshot_cleanliness(ax_c, study)

    _caption(fig, CAPTIONS["figure_03_decision_consequence"](study))
    return fig


def figure_04_benchmark_defeat(study: LoadedStudy) -> plt.Figure:
    apply_style()
    fig = plt.figure(figsize=(14, 10))
    gs = fig.add_gridspec(2, 2, left=0.08, right=0.96, top=0.86, bottom=0.16, hspace=0.46, wspace=0.34)
    figure_title(fig, "Figure 4. Benchmark Defeat", "Matched-date divergence for EWR versus substitute diagnostics.")

    ax_a = fig.add_subplot(gs[:, 0])
    panel_label(ax_a, "A", "Matched-Pair Divergence")
    ewr = [pair.ewr_divergence_score for pair in study.matched_pairs]
    bench = [pair.benchmark_divergence_score for pair in study.matched_pairs]
    labels = [str(idx + 1) for idx, _pair in enumerate(study.matched_pairs)]
    ax_a.scatter(bench, ewr, s=170, c=PALETTE.ewr_primary, alpha=0.92, edgecolor="white", linewidth=1.0)
    lim = max(max(ewr, default=1.0), max(bench, default=1.0)) * 1.08
    ax_a.plot([0, lim], [0, lim], linestyle="--", color=PALETTE.muted, linewidth=1.0)
    for bx, ex, label in zip(bench, ewr, labels, strict=True):
        ax_a.text(bx, ex, label, fontsize=7.6, color="white", ha="center", va="center", fontweight="semibold")
    key_text = "\n".join(f"{idx + 1}: {pair.left_snapshot_id} vs {pair.right_snapshot_id}" for idx, pair in enumerate(study.matched_pairs))
    ax_a.text(
        0.035,
        0.965,
        key_text,
        transform=ax_a.transAxes,
        ha="left",
        va="top",
        fontsize=6.9,
        color=PALETTE.muted,
        linespacing=1.25,
        bbox={"boxstyle": "round,pad=0.35,rounding_size=0.02", "facecolor": "white", "edgecolor": PALETTE.grid, "linewidth": 0.65},
    )
    ax_a.set_xlabel("Benchmark divergence score")
    ax_a.set_ylabel("EWR divergence score")
    clean_axis(ax_a, grid_x=True, grid_y=True)

    ax_b = fig.add_subplot(gs[0, 1])
    panel_label(ax_b, "B", "Excess Divergence by Pair")
    excess = [pair.ewr_divergence_score - pair.benchmark_divergence_score for pair in study.matched_pairs]
    y_pos = np.arange(len(study.matched_pairs))
    ax_b.barh(y_pos, excess, color=PALETTE.ewr_secondary)
    ax_b.set_yticks(y_pos, labels)
    ax_b.axvline(0.25, color=PALETTE.kill, linestyle="--", linewidth=1.0)
    ax_b.set_xlabel("EWR minus benchmark divergence")
    clean_axis(ax_b, grid_x=True)

    ax_c = fig.add_subplot(gs[1, 1])
    panel_label(ax_c, "C", "Label-Flip Count by Pair")
    flip_counts = [float(pair.outputs.get("label_flip_count", 0.0)) for pair in study.matched_pairs]
    ax_c.vlines(np.arange(len(flip_counts)), 0, flip_counts, color=PALETTE.accent, linewidth=4)
    ax_c.scatter(np.arange(len(flip_counts)), flip_counts, color=PALETTE.accent, s=80, edgecolor="white", linewidth=0.9)
    ax_c.set_xticks(np.arange(len(flip_counts)), labels)
    ax_c.set_ylabel("Thesis label flips")
    clean_axis(ax_c, grid_y=True)

    _caption(fig, CAPTIONS["figure_04_benchmark_defeat"](study))
    return fig


def figure_05_contamination(study: LoadedStudy) -> plt.Figure:
    apply_style()
    left, _ = pair_contexts(study, study.best_pair)
    fig = plt.figure(figsize=(14, 10))
    gs = fig.add_gridspec(2, 2, left=0.08, right=0.96, top=0.86, bottom=0.17, hspace=0.48, wspace=0.34)
    figure_title(fig, "Figure 5. Contamination Control Inside the Feasible Set", "Solve-time cone constraints versus no-cone alternatives.")

    ax_a = fig.add_subplot(gs[0, 0])
    panel_label(ax_a, "A", "Per-Thesis Contamination Ratio")
    _plot_cone_vs_no_cone(ax_a, study, left.snapshot_bundle.snapshot_id)

    ax_b = fig.add_subplot(gs[0, 1])
    panel_label(ax_b, "B", "Mean Improvement by Snapshot")
    _plot_contamination_improvement_by_snapshot(ax_b, study)

    ax_c = fig.add_subplot(gs[1, :])
    panel_label(ax_c, "C", "Target and Nuisance P&L")
    _plot_target_nuisance_bars(ax_c, study, left.snapshot_bundle.snapshot_id)

    _caption(fig, CAPTIONS["figure_05_contamination"](study))
    return fig


def figure_06_stress(study: LoadedStudy) -> plt.Figure:
    apply_style()
    contexts = ordered_contexts(study)
    fig = plt.figure(figsize=(14, 9))
    gs = fig.add_gridspec(2, 1, left=0.11, right=0.92, top=0.84, bottom=0.20, hspace=0.45)
    figure_title(fig, "Figure 6. Stress Coarsening Without Contract Loss", "Contract count and classical rank versus executable resolution.")

    ax_a = fig.add_subplot(gs[0, 0])
    panel_label(ax_a, "A", "Menu Count and Classical Rank")
    dates = [context.snapshot_bundle.snapshot_id for context in contexts]
    counts = [len(context.menu.instruments) for context in contexts]
    ranks = [float(study.ranks_by_snapshot[context.snapshot_bundle.snapshot_id].outputs["global_span_rank"]) for context in contexts]
    ax_a.plot(dates, counts, color=PALETTE.ewr_primary, linewidth=2.0, marker="o", label="instrument count")
    ax_a2 = ax_a.twinx()
    ax_a2.plot(dates, ranks, color=PALETTE.benchmark, linewidth=1.8, marker="s", label="global span rank")
    ax_a.set_ylabel("Instrument count")
    ax_a2.set_ylabel("Global span rank")
    clean_axis(ax_a, grid_y=True)
    ax_a.spines["right"].set_visible(False)
    ax_a2.spines["top"].set_visible(False)
    ax_a2.spines["left"].set_visible(False)
    _set_sparse_xticks(ax_a, dates)

    ax_b = fig.add_subplot(gs[1, 0])
    panel_label(ax_b, "B", "Tensor Tail and Partition Coarsening")
    tail = [_smallest_positive(context.snapshot_bundle.tensor.eigenvalues) for context in contexts]
    components = [len(context.snapshot_bundle.partition.components_by_budget[next(iter(context.snapshot_bundle.partition.components_by_budget))]) for context in contexts]
    ax_b.plot(dates, tail, color=PALETTE.accent, linewidth=2.0, marker="o", label="smallest positive eigenvalue")
    ax_b.set_ylabel("Smallest positive eigenvalue")
    ax_b2 = ax_b.twinx()
    ax_b2.plot(dates, components, color=PALETTE.kill, linewidth=1.8, marker="D", label="component count")
    ax_b2.set_ylabel("Primary-budget components")
    clean_axis(ax_b, grid_y=True)
    ax_b.spines["right"].set_visible(False)
    ax_b2.spines["top"].set_visible(False)
    ax_b2.spines["left"].set_visible(False)
    _set_sparse_xticks(ax_b, dates)

    _caption(fig, CAPTIONS["figure_06_stress"](study))
    return fig


def figure_07_stability(study: LoadedStudy) -> plt.Figure:
    apply_style()
    contexts = ordered_contexts(study)
    fig = plt.figure(figsize=(14, 10))
    gs = fig.add_gridspec(2, 2, left=0.08, right=0.96, top=0.86, bottom=0.18, hspace=0.50, wspace=0.34)
    figure_title(fig, "Figure 7. Atlas Stability and Identification", "Registered thresholds are drawn explicitly.")

    metrics = {
        "chart_label_agreement": [context.stability_evidence.chart_label_agreement for context in contexts],
        "chart_partition_edit_distance": [context.stability_evidence.chart_partition_edit_distance for context in contexts],
        "quote_pairwise_cv": [context.stability_evidence.quote_pairwise_cv for context in contexts],
        "duplication_cost_rel_error": [context.stability_evidence.duplication_cost_rel_error for context in contexts],
    }
    thresholds = {
        "chart_label_agreement": 0.90,
        "chart_partition_edit_distance": 0.10,
        "quote_pairwise_cv": 0.20,
        "duplication_cost_rel_error": 1.0e-6,
    }
    titles = {
        "chart_label_agreement": "Chart Label Agreement",
        "chart_partition_edit_distance": "Partition Edit Distance",
        "quote_pairwise_cv": "Quote Pairwise CV",
        "duplication_cost_rel_error": "Duplication Error",
    }
    for ax, key, label in zip(
        [fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1]), fig.add_subplot(gs[1, 0]), fig.add_subplot(gs[1, 1])],
        metrics.keys(),
        ["A", "B", "C", "D"],
        strict=True,
    ):
        panel_label(ax, label, titles[key])
        dates = [context.snapshot_bundle.snapshot_id for context in contexts]
        ax.plot(dates, metrics[key], color=PALETTE.ewr_primary, linewidth=1.8, marker="o")
        ax.axhline(thresholds[key], color=PALETTE.kill, linestyle="--", linewidth=1.0)
        clean_axis(ax, grid_y=True)
        _set_sparse_xticks(ax, dates)

    _caption(fig, CAPTIONS["figure_07_stability"](study))
    return fig


def figure_08_governance(study: LoadedStudy) -> plt.Figure:
    apply_style()
    contexts = ordered_contexts(study)
    fig = plt.figure(figsize=(14, 10))
    gs = fig.add_gridspec(2, 2, left=0.08, right=0.96, top=0.86, bottom=0.16, hspace=0.48, wspace=0.34)
    figure_title(fig, "Figure 8. Institutional Governance Surface", "Thesis state history and memo output.")

    ax_a = fig.add_subplot(gs[:, 0])
    panel_label(ax_a, "A", "Thesis Gate Heatmap")
    thesis_ids = list(contexts[0].snapshot_bundle.thesis_records.keys())
    statuses = np.array(
        [[_status_code(context.snapshot_bundle.thesis_records[thesis_id].decision.status.value) for context in contexts] for thesis_id in thesis_ids],
        dtype=float,
    )
    cmap = ListedColormap([PALETTE.unidentified, PALETTE.reroute, PALETTE.kill, PALETTE.accept])
    ax_a.imshow(statuses, aspect="auto", cmap=cmap, vmin=0, vmax=3)
    ax_a.set_xticks(np.arange(len(contexts)), _sparse_labels([context.snapshot_bundle.snapshot_id for context in contexts], max_labels=8), rotation=30, ha="right")
    ax_a.set_yticks(np.arange(len(thesis_ids)), [_short_thesis_label(thesis_id) for thesis_id in thesis_ids])
    ax_a.set_xticks(np.arange(-0.5, len(contexts), 1), minor=True)
    ax_a.set_yticks(np.arange(-0.5, len(thesis_ids), 1), minor=True)
    ax_a.grid(which="minor", color="white", linewidth=0.55)
    ax_a.tick_params(length=0)
    ax_a.set_xlabel("Snapshot")
    ax_a.set_ylabel("")

    ax_b = fig.add_subplot(gs[0, 1])
    panel_label(ax_b, "B", "State Counts by Snapshot")
    dates = [context.snapshot_bundle.snapshot_id for context in contexts]
    status_names = ["ACCEPT", "REROUTE", "KILL", "UNIDENTIFIED"]
    bottoms = np.zeros(len(contexts))
    for status_name in status_names:
        counts = np.array(
            [
                sum(1 for record in context.snapshot_bundle.thesis_records.values() if record.decision.status.value == status_name)
                for context in contexts
            ],
            dtype=float,
        )
        ax_b.bar(dates, counts, bottom=bottoms, color=status_color(status_name), label=status_name, width=0.7)
        bottoms += counts
    clean_axis(ax_b, grid_y=True)
    _set_sparse_xticks(ax_b, dates)
    ax_b.legend(ncol=4, loc="upper center", bbox_to_anchor=(0.5, 1.01), fontsize=7.4, handlelength=1.5, columnspacing=0.9)

    ax_c = fig.add_subplot(gs[1, 1])
    panel_label(ax_c, "C", "Selected Memo Excerpt")
    ax_c.axis("off")
    memo_id = contexts[-2].snapshot_bundle.snapshot_id
    raw_memo = " ".join(study.memos[memo_id].replace("\n", " ").strip().split())
    if len(raw_memo) > 720:
        raw_memo = raw_memo[:720].rsplit(" ", 1)[0] + " ..."
    memo_text = fill(raw_memo, 58)
    ax_c.text(0.0, 1.0, memo_text, ha="left", va="top", fontsize=7.5, color=PALETTE.text, linespacing=1.48)

    _caption(fig, CAPTIONS["figure_08_governance"](study))
    return fig


def figure_a1_matrix_library(study: LoadedStudy) -> plt.Figure:
    apply_style()
    contexts = ordered_contexts(study)
    rows = max((len(contexts) + 2) // 3, 1)
    fig = plt.figure(figsize=(15, max(11, 3.5 * rows)))
    gs = fig.add_gridspec(rows, 3, hspace=0.42, wspace=0.25)
    figure_title(fig, "Appendix Figure A1. Full Pairwise Matrix Library")
    vmax = max(np.nanmax(matrix_values(context.snapshot_bundle.pairwise.values)) for context in contexts)
    for ax, context, idx in zip([fig.add_subplot(gs[i // 3, i % 3]) for i in range(len(contexts))], contexts, range(len(contexts)), strict=True):
        panel_label(ax, f"A{idx + 1}", context.snapshot_bundle.snapshot_id)
        _plot_pairwise_matrix(ax, context.snapshot_bundle.pairwise, vmax=vmax)
    _caption(fig, CAPTIONS["figure_a1_matrix_library"](study))
    return fig


def figure_a2_partition_atlas(study: LoadedStudy) -> plt.Figure:
    apply_style()
    contexts = ordered_contexts(study)
    rows = max((len(contexts) + 2) // 3, 1)
    fig = plt.figure(figsize=(15, max(11, 3.5 * rows)))
    gs = fig.add_gridspec(rows, 3, hspace=0.42, wspace=0.25)
    figure_title(fig, "Appendix Figure A2. Budget Partition Atlas")
    for ax, context, idx in zip([fig.add_subplot(gs[i // 3, i % 3]) for i in range(len(contexts))], contexts, range(len(contexts)), strict=True):
        panel_label(ax, f"A{idx + 1}", context.snapshot_bundle.snapshot_id)
        _plot_partition(ax, context.snapshot_bundle.partition, context.snapshot_bundle.pairwise.world_ids)
    _caption(fig, CAPTIONS["figure_a2_partition_atlas"](study))
    return fig


def figure_a3_matched_gallery(study: LoadedStudy) -> plt.Figure:
    apply_style()
    fig = plt.figure(figsize=(14, 9))
    gs = fig.add_gridspec(2, 2, hspace=0.42, wspace=0.3)
    figure_title(fig, "Appendix Figure A3. Matched-Date Gallery")

    ax_a = fig.add_subplot(gs[:, 0])
    panel_label(ax_a, "A", "Matched-Pair Summary")
    x = np.arange(len(study.matched_pairs))
    ax_a.bar(x, [pair.ewr_divergence_score for pair in study.matched_pairs], color=PALETTE.ewr_primary, width=0.65, label="EWR")
    ax_a.plot(x, [pair.benchmark_divergence_score for pair in study.matched_pairs], color=PALETTE.kill, marker="o", linewidth=1.4, label="benchmark")
    ax_a.set_xticks(x, [pair.left_snapshot_id for pair in study.matched_pairs], rotation=35, ha="right")
    ax_a.set_ylabel("Divergence score")
    ax_a.legend(loc="upper right")
    clean_axis(ax_a, grid_y=True)

    ax_b = fig.add_subplot(gs[0, 1])
    panel_label(ax_b, "B", "Tail-Eigen Contribution")
    values = [float(pair.outputs.get("tail_eigen_log_ratio", 0.0)) for pair in study.matched_pairs]
    ax_b.scatter(values, np.arange(len(values)), s=120, color=PALETTE.accent)
    ax_b.set_yticks(np.arange(len(values)), [pair.left_snapshot_id for pair in study.matched_pairs])
    ax_b.set_xlabel("Tail eigen log ratio")
    clean_axis(ax_b, grid_x=True)

    ax_c = fig.add_subplot(gs[1, 1])
    panel_label(ax_c, "C", "Partition Topology Distance")
    values = [float(pair.outputs.get("partition_topology_distance", 0.0)) for pair in study.matched_pairs]
    ax_c.vlines(np.arange(len(values)), 0, values, color=PALETTE.ewr_secondary, linewidth=4)
    ax_c.scatter(np.arange(len(values)), values, color=PALETTE.ewr_secondary, s=80, edgecolor="white", linewidth=0.9)
    ax_c.set_xticks(np.arange(len(values)), [pair.left_snapshot_id for pair in study.matched_pairs], rotation=35, ha="right")
    ax_c.set_ylabel("Topology distance")
    clean_axis(ax_c, grid_y=True)

    _caption(fig, CAPTIONS["figure_a3_matched_gallery"](study))
    return fig


def figure_a4_menu_expansion(study: LoadedStudy) -> plt.Figure:
    apply_style()
    panel_count = len(study.menu_expansions) + 1
    rows = max((panel_count + 2) // 3, 1)
    fig = plt.figure(figsize=(15, max(11, 3.4 * rows)))
    gs = fig.add_gridspec(rows, 3, hspace=0.5, wspace=0.35)
    figure_title(fig, "Appendix Figure A4. Menu Expansion Value")

    for ax, expansion, idx in zip([fig.add_subplot(gs[i // 3, i % 3]) for i in range(len(study.menu_expansions))], study.menu_expansions, range(len(study.menu_expansions)), strict=True):
        panel_label(ax, f"A{idx + 1}", expansion.snapshot_id)
        steps = list(expansion.steps)
        x = np.arange(1, len(steps) + 1)
        y = [step.expansion_score for step in steps]
        ax.step(x, y, where="mid", color=PALETTE.ewr_primary, linewidth=1.8)
        ax.scatter(x, y, color=PALETTE.accent, s=55)
        ax.set_xlabel("Expansion step")
        ax.set_ylabel("Expansion score")
        clean_axis(ax, grid_y=True)

    ax_last = fig.add_subplot(gs[(panel_count - 1) // 3, (panel_count - 1) % 3])
    panel_label(ax_last, f"A{len(study.menu_expansions) + 1}", "Best Block Ranking")
    block_scores: dict[str, list[float]] = {}
    for expansion in study.menu_expansions:
        for step in expansion.steps:
            block_scores.setdefault(step.added_block_id, []).append(step.expansion_score)
    ordered = sorted(((np.mean(scores), block_id) for block_id, scores in block_scores.items()), reverse=True)
    ax_last.barh(np.arange(len(ordered)), [score for score, _ in ordered], color=PALETTE.ewr_secondary)
    ax_last.set_yticks(np.arange(len(ordered)), [block_id for _, block_id in ordered])
    ax_last.invert_yaxis()
    clean_axis(ax_last, grid_x=True)

    _caption(fig, CAPTIONS["figure_a4_menu_expansion"](study))
    return fig


def figure_a5_failure_rules(study: LoadedStudy) -> plt.Figure:
    apply_style()
    fig = plt.figure(figsize=(14, 9))
    gs = fig.add_gridspec(1, 2, wspace=0.35)
    figure_title(fig, "Appendix Figure A5. Falsification and Failure Rules")

    ax_a = fig.add_subplot(gs[0, 0])
    panel_label(ax_a, "A", "Rule Metrics vs Thresholds")
    failures = list(study.flagship.failure_artifacts)
    y = np.arange(len(failures))
    metrics = [float(f.metric_value or 0.0) for f in failures]
    thresholds = [float(f.threshold_value or 0.0) for f in failures]
    ax_a.barh(y, metrics, color=[PALETTE.kill if f.triggered else PALETTE.ewr_secondary for f in failures])
    ax_a.scatter(thresholds, y, color=PALETTE.text, s=45, marker="|")
    ax_a.set_yticks(y, [f.rule_id for f in failures])
    ax_a.set_xlabel("Metric value")
    clean_axis(ax_a, grid_x=True)

    ax_b = fig.add_subplot(gs[0, 1])
    panel_label(ax_b, "B", "Failure Status")
    ax_b.axis("off")
    lines = []
    for failure in failures:
        status = "TRIGGERED" if failure.triggered else "CLEARED"
        lines.append(f"{failure.rule_id}: {status}\n{failure.message}")
    ax_b.text(0.0, 1.0, "\n\n".join(lines), ha="left", va="top", fontsize=8.4, color=PALETTE.text, linespacing=1.6)

    _caption(fig, CAPTIONS["figure_a5_failure_rules"](study))
    return fig


def figure_a6_lineage(study: LoadedStudy) -> plt.Figure:
    apply_style()
    fig = plt.figure(figsize=(14, 9))
    gs = fig.add_gridspec(2, 2, hspace=0.42, wspace=0.32)
    figure_title(fig, "Appendix Figure A6. Public Source Lineage and Validation")

    ax_a = fig.add_subplot(gs[:, 0])
    panel_label(ax_a, "A", "Source Artifact Table")
    ax_a.axis("off")
    rows = []
    for source in study.source_artifacts:
        rows.append(
            f"{source.source_type}\nrows {source.selected_row_count}/{source.raw_row_count} · "
            f"selector {source.selector} · hash {source.source_sha256[:12]}"
        )
    ax_a.text(0.0, 1.0, "\n\n".join(rows), ha="left", va="top", fontsize=8.6, color=PALETTE.text, linespacing=1.65)

    ax_b = fig.add_subplot(gs[0, 1])
    panel_label(ax_b, "B", "Validation Summary")
    ax_b.axis("off")
    validation = study.validation
    validation_text = (
        f"pass_flag: {validation.pass_flag}\n"
        f"snapshot_count: {len(validation.snapshot_ids)}\n"
        f"source_count: {len(validation.source_artifact_ids)}\n"
        f"failure_count: {len(validation.failure_messages)}"
        if validation is not None
        else "no validation artifact"
    )
    ax_b.text(0.0, 1.0, validation_text, ha="left", va="top", fontsize=10, color=PALETTE.text, linespacing=1.7)

    ax_c = fig.add_subplot(gs[1, 1])
    panel_label(ax_c, "C", "Artifact Chain")
    ax_c.axis("off")
    package = study.package
    lines = [
        f"package: {(package.artifact_id[:12] if package else 'n/a')}",
        f"validation: {(study.validation.artifact_id[:12] if study.validation else 'n/a')}",
        f"flagship: {study.flagship.artifact_id[:12]}",
        f"summary export: {str(study.export.get('artifact_id', 'n/a'))[:12]}",
    ]
    ax_c.text(0.0, 1.0, "\n".join(lines), ha="left", va="top", fontsize=10, color=PALETTE.text, linespacing=1.8)

    _caption(fig, CAPTIONS["figure_a6_lineage"](study))
    return fig


def figure_a7_memo_book(study: LoadedStudy) -> plt.Figure:
    apply_style()
    contexts = ordered_contexts(study)
    rows = max((len(contexts) + 1) // 2, 1)
    fig = plt.figure(figsize=(15, max(11, 2.8 * rows)))
    gs = fig.add_gridspec(rows, 2, hspace=0.45, wspace=0.28)
    figure_title(fig, "Appendix Figure A7. Memo Appendix Set")
    for ax, context, idx in zip([fig.add_subplot(gs[i // 2, i % 2]) for i in range(len(contexts))], contexts, range(len(contexts)), strict=True):
        panel_label(ax, f"A{idx + 1}", context.snapshot_bundle.snapshot_id)
        ax.axis("off")
        text = fill(study.memos[context.snapshot_bundle.snapshot_id].replace("\n", " ").strip(), 58)
        ax.text(0.0, 1.0, text, ha="left", va="top", fontsize=7.8, color=PALETTE.text, linespacing=1.45)
    _caption(fig, CAPTIONS["figure_a7_memo_book"](study))
    return fig


def _plot_pairwise_matrix(
    ax: plt.Axes,
    pairwise,
    vmax: float | None = None,
    title: str | None = None,
    *,
    show_colorbar: bool = True,
) -> None:
    values = matrix_values(pairwise.values)
    values = values.astype(float)
    if values.shape[0] == values.shape[1]:
        np.fill_diagonal(values, np.nan)
    cmap = LinearSegmentedColormap.from_list("ewr_matrix", [PALETTE.matrix_low, PALETTE.matrix_mid, PALETTE.matrix_high])
    cmap.set_bad("#FFFFFF")
    finite_values = values[np.isfinite(values)]
    vmax = float(vmax if vmax is not None else np.nanmax(finite_values) if finite_values.size else 1.0)
    norm = PowerNorm(gamma=0.58, vmin=0.0, vmax=max(vmax, 1.0e-8))
    im = ax.imshow(values, cmap=cmap, norm=norm, aspect="equal", interpolation="nearest")
    if title:
        ax.set_title(title, fontsize=7.8, pad=3, color=PALETTE.muted)
    labels = world_display_labels(pairwise.world_ids)
    xlabels = labels if len(labels) <= 12 else [str(i + 1) for i in range(len(labels))]
    ylabels = labels if len(labels) <= 12 else [str(i + 1) for i in range(len(labels))]
    ax.set_xticks(np.arange(len(labels)), xlabels, rotation=45, ha="right")
    ax.set_yticks(np.arange(len(labels)), ylabels)
    ax.set_xticks(np.arange(-0.5, len(labels), 1), minor=True)
    ax.set_yticks(np.arange(-0.5, len(labels), 1), minor=True)
    ax.grid(which="minor", color="white", linewidth=0.9)
    ax.tick_params(length=0)
    ax.set_xlabel("World node")
    ax.set_ylabel("World node")
    for spine in ax.spines.values():
        spine.set_visible(False)
    if show_colorbar:
        cbar = plt.colorbar(im, ax=ax, fraction=0.046, pad=0.03)
        cbar.ax.tick_params(labelsize=6.8, length=2)
        cbar.outline.set_linewidth(0.55)
        cbar.set_label("capital", fontsize=7.2, color=PALETTE.muted)


def _plot_partition(
    ax: plt.Axes,
    partition,
    world_ids: tuple[str, ...],
    title: str | None = None,
    *,
    show_ylabel: bool = True,
) -> None:
    labels = world_display_labels(world_ids)
    budget_keys = [str(budget) for budget in partition.budgets]
    budget_labels = [_fmt_budget(_coerce_float(budget)) for budget in partition.budgets]
    data = np.zeros((len(world_ids), len(budget_keys)), dtype=float)
    for budget_index, budget in enumerate(budget_keys):
        components = partition.components_by_budget.get(budget, ())
        for comp_idx, component in enumerate(components, start=1):
            for world_id in component:
                data[world_ids.index(world_id), budget_index] = comp_idx
    cmap = ListedColormap(["#F6F7F8", "#DCE8EE", "#BFD2DD", "#91B1C2", "#5E869B", "#1F4E66", "#12324A"])
    ax.imshow(data, aspect="auto", cmap=cmap, vmin=0, vmax=max(np.max(data), 1), interpolation="nearest")
    if title:
        ax.set_title(title, fontsize=7.6, pad=2, color=PALETTE.muted)
    ax.set_xticks(np.arange(len(budget_labels)), budget_labels, rotation=0)
    ax.set_yticks(np.arange(len(labels)), labels if show_ylabel else [])
    ax.set_xticks(np.arange(-0.5, len(budget_labels), 1), minor=True)
    ax.set_yticks(np.arange(-0.5, len(labels), 1), minor=True)
    ax.grid(which="minor", color="white", linewidth=0.9)
    ax.set_xlabel("Budget")
    ax.set_ylabel("World" if show_ylabel else "")
    ax.tick_params(length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)


def _plot_thesis_strip(ax: plt.Axes, left_records, right_records=None, column_labels: tuple[str, str] | None = None) -> None:
    thesis_ids = list(left_records.keys())
    compare = right_records is not None
    columns = 2 if compare else 1
    ax.set_xlim(-0.86, columns)
    ax.set_ylim(-0.62, len(thesis_ids))
    ax.invert_yaxis()
    ax.axis("off")
    labels = column_labels if column_labels is not None else ("left", "right")
    for col in range(columns):
        ax.text(col + 0.48, -0.30, labels[col] if compare else "current", ha="center", va="center", fontsize=7.8, color=PALETTE.muted)
    for row, thesis_id in enumerate(thesis_ids):
        ax.hlines(row + 0.92, -0.82, columns - 0.05, color=PALETTE.grid, linewidth=0.55)
        left = left_records[thesis_id]
        cells = [left]
        if compare:
            cells.append(right_records[thesis_id])
        for col, cell in enumerate(cells):
            rect = plt.Rectangle((col + 0.07, row + 0.17), 0.82, 0.64, color=status_color(cell.decision.status.value), alpha=0.96)
            ax.add_patch(rect)
            ax.text(col + 0.48, row + 0.38, cell.decision.status.value, ha="center", va="center", fontsize=7.1, color="white", fontweight="semibold")
            text = f"C={_fmt(cell.decision.minimum_capital_to_isolation)}   chi={_fmt(cell.decision.contamination_score)}"
            ax.text(col + 0.48, row + 0.64, text, ha="center", va="center", fontsize=6.1, color="white")
        ax.text(-0.05, row + 0.50, _short_thesis_label(thesis_id), ha="right", va="center", fontsize=7.5, color=PALETTE.text)


def _plot_menu_parity(ax: plt.Axes, left, right) -> None:
    left_points = _menu_points(left)
    right_points = _menu_points(right)
    if left_points.size:
        ax.scatter(left_points[:, 0], left_points[:, 1], color=PALETTE.ewr_primary, s=28, alpha=0.64, label=left.snapshot_bundle.snapshot_id)
    if right_points.size:
        ax.scatter(right_points[:, 0], right_points[:, 1], color=PALETTE.accent, s=15, alpha=0.78, label=right.snapshot_bundle.snapshot_id)
    ax.set_xlabel("Days to expiry")
    ax.set_ylabel("Strike")
    clean_axis(ax, grid_x=True, grid_y=True)
    ax.legend(loc="upper left", handletextpad=0.35, borderaxespad=0.15)
    table_text = (
        f"menu jaccard: {study_metric(left, right, 'menu_jaccard')}\n"
        f"span rank: {study_metric(left, right, 'global_span_rank')}\n"
        f"jacobian rank: {study_metric(left, right, 'jacobian_rank')}\n"
        f"greek rank: {study_metric(left, right, 'greek_rank')}"
    )
    ax.text(
        0.985,
        0.035,
        table_text,
        transform=ax.transAxes,
        ha="right",
        va="bottom",
        fontsize=7.4,
        color=PALETTE.text,
        linespacing=1.35,
        bbox={"boxstyle": "round,pad=0.35,rounding_size=0.02", "facecolor": "white", "edgecolor": PALETTE.grid, "linewidth": 0.7},
    )


def _plot_spectrum(ax: plt.Axes, left, right) -> None:
    x = np.arange(1, len(left.snapshot_bundle.tensor.eigenvalues) + 1)
    ax.vlines(x, np.minimum(left.snapshot_bundle.tensor.eigenvalues, right.snapshot_bundle.tensor.eigenvalues), np.maximum(left.snapshot_bundle.tensor.eigenvalues, right.snapshot_bundle.tensor.eigenvalues), color=PALETTE.grid, linewidth=1.2, zorder=1)
    ax.plot(x, left.snapshot_bundle.tensor.eigenvalues, color=PALETTE.ewr_primary, linewidth=2.0, marker="o", markersize=4.5, label=left.snapshot_bundle.snapshot_id, zorder=2)
    ax.plot(x, right.snapshot_bundle.tensor.eigenvalues, color=PALETTE.accent, linewidth=1.8, marker="s", markersize=4.2, label=right.snapshot_bundle.snapshot_id, zorder=3)
    ax.set_yscale("log")
    ax.set_xlabel("Eigenvalue rank")
    ax.set_ylabel("Eigenvalue")
    ax.axvspan(len(x) - 1.5, len(x) + 0.5, color=PALETTE.accent, alpha=0.08)
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    clean_axis(ax, grid_y=True)
    ax.legend(loc="upper right", handlelength=1.8)


def _plot_forward_contamination_compare(ax: plt.Axes, study: LoadedStudy, left_snapshot_id: str, right_snapshot_id: str) -> None:
    thesis_ids = list(context_by_snapshot(study, left_snapshot_id).snapshot_bundle.thesis_records.keys())
    left_attr = study.forward_attribution.get(left_snapshot_id, {})
    right_attr = study.forward_attribution.get(right_snapshot_id, {})
    x = np.arange(len(thesis_ids))
    width = 0.36
    left_values = [left_attr.get(thesis_id, (_nan_attr(thesis_id), _nan_attr(thesis_id)))[0].contamination_ratio for thesis_id in thesis_ids]
    right_values = [right_attr.get(thesis_id, (_nan_attr(thesis_id), _nan_attr(thesis_id)))[0].contamination_ratio for thesis_id in thesis_ids]
    ax.bar(x - width / 2, left_values, width=width, color=PALETTE.ewr_primary, label=left_snapshot_id)
    ax.bar(x + width / 2, right_values, width=width, color=PALETTE.accent, label=right_snapshot_id)
    ax.axhline(0.5, color=PALETTE.kill, linestyle="--", linewidth=1.0)
    ax.set_yscale("symlog", linthresh=0.1)
    ax.set_xticks(x, [_short_thesis_label(thesis_id) for thesis_id in thesis_ids], rotation=22, ha="right")
    ax.set_ylabel("Nuisance / target ratio")
    clean_axis(ax, grid_y=True)
    ax.legend(loc="upper right", handlelength=1.5)


def _plot_flagship_ledger(ax: plt.Axes, study: LoadedStudy) -> None:
    pair = study.best_pair
    ax.axis("off")
    entries = [
        ("Matched pairs", f"{len(study.matched_pairs)}"),
        ("Hard fails", f"{int(study.flagship.summary_metrics.get('hard_fail_count', sum(1 for failure in study.flagship.failure_artifacts if failure.triggered)))}"),
        ("EWR divergence", f"{pair.ewr_divergence_score:.2f}"),
        ("Benchmark divergence", f"{pair.benchmark_divergence_score:.2f}"),
        ("Excess", f"{pair.ewr_divergence_score - pair.benchmark_divergence_score:.2f}"),
        ("Label flips", f"{float(pair.outputs.get('label_flip_count', 0.0)):.0f}"),
        ("Topology distance", f"{float(pair.outputs.get('partition_topology_distance', 0.0)):.2f}"),
    ]
    left_margin = 0.015
    usable = 0.97
    cell_w = usable / len(entries)
    for idx, (label, value) in enumerate(entries):
        x0 = left_margin + idx * cell_w
        rect = plt.Rectangle((x0, 0.14), cell_w - 0.012, 0.70, transform=ax.transAxes, facecolor=PALETTE.heat_neutral, edgecolor=PALETTE.grid, linewidth=0.75)
        ax.add_patch(rect)
        ax.text(x0 + 0.018, 0.64, label, transform=ax.transAxes, ha="left", va="center", fontsize=7.3, color=PALETTE.muted)
        ax.text(x0 + 0.018, 0.38, value, transform=ax.transAxes, ha="left", va="center", fontsize=13.0, color=PALETTE.text, fontweight="semibold")
    ax.text(
        0.015,
        0.02,
        "Ledger values are read from persisted matched-pair artifacts; no smoothing or visual re-estimation is applied.",
        transform=ax.transAxes,
        ha="left",
        va="bottom",
        fontsize=7.4,
        color=PALETTE.muted,
    )


def _plot_transition_matrix(ax: plt.Axes, study: LoadedStudy) -> None:
    status_order = ["ACCEPT", "REROUTE", "KILL", "UNIDENTIFIED"]
    matrix = np.zeros((4, 4), dtype=float)
    for pair in study.matched_pairs:
        left, right = pair_contexts(study, pair)
        for thesis_id in left.snapshot_bundle.thesis_records:
            i = status_order.index(left.snapshot_bundle.thesis_records[thesis_id].decision.status.value)
            j = status_order.index(right.snapshot_bundle.thesis_records[thesis_id].decision.status.value)
            matrix[i, j] += 1
    im = ax.imshow(matrix, cmap="Blues")
    ax.set_xticks(np.arange(4), status_order, rotation=35, ha="right")
    ax.set_yticks(np.arange(4), status_order)
    ax.set_xlabel("Right-date state")
    ax.set_ylabel("Left-date state")
    for i in range(4):
        for j in range(4):
            ax.text(j, i, int(matrix[i, j]), ha="center", va="center", color="white" if matrix[i, j] > matrix.max() * 0.35 else PALETTE.text, fontsize=8)
    plt.colorbar(im, ax=ax, fraction=0.046, pad=0.03)


def _plot_forward_snapshot_cleanliness(ax: plt.Axes, study: LoadedStudy) -> None:
    snapshots = list(study.forward_attribution.keys())
    means = []
    for snapshot_id in snapshots:
        values = [pair[0].contamination_ratio for pair in study.forward_attribution[snapshot_id].values()]
        means.append(float(np.mean(values) if values else np.nan))
    ax.plot(snapshots, means, color=PALETTE.ewr_primary, linewidth=2.0, marker="o")
    ax.axhline(0.5, color=PALETTE.kill, linestyle="--", linewidth=1.0)
    ax.set_ylabel("Mean forward contamination ratio")
    _set_sparse_xticks(ax, snapshots)
    clean_axis(ax, grid_y=True)


def _plot_cone_vs_no_cone(ax: plt.Axes, study: LoadedStudy, snapshot_id: str) -> None:
    thesis_ids = list(context_by_snapshot(study, snapshot_id).snapshot_bundle.thesis_records.keys())
    x = np.arange(len(thesis_ids))
    cone = [study.forward_attribution[snapshot_id][thesis_id][0].contamination_ratio for thesis_id in thesis_ids]
    no_cone = [study.forward_attribution[snapshot_id][thesis_id][1].contamination_ratio for thesis_id in thesis_ids]
    ax.plot(x, cone, color=PALETTE.ewr_primary, marker="o", linewidth=1.9, label="cone")
    ax.plot(x, no_cone, color=PALETTE.kill, marker="s", linewidth=1.5, label="no cone")
    ax.set_xticks(x, [_short_thesis_label(thesis_id) for thesis_id in thesis_ids], rotation=22, ha="right")
    ax.set_yscale("symlog", linthresh=0.01)
    upper = max([abs(float(value)) for value in [*cone, *no_cone] if np.isfinite(float(value))] or [1.0])
    powers = list(range(-2, int(np.ceil(np.log10(max(upper, 1.0)))) + 1, 2))
    ax.set_ylim(-0.015, upper * 1.6)
    ax.set_yticks([0.0, *[10.0**power for power in powers]])
    ax.set_yticklabels(["0", *[rf"$10^{{{power}}}$" for power in powers]])
    ax.set_ylabel("Contamination ratio")
    clean_axis(ax, grid_y=True)
    ax.legend(loc="upper right")


def _plot_contamination_improvement_by_snapshot(ax: plt.Axes, study: LoadedStudy) -> None:
    snapshots = list(study.forward_attribution.keys())
    values = []
    for snapshot_id in snapshots:
        improvements = []
        for cone, no_cone in study.forward_attribution[snapshot_id].values():
            denom = max(abs(no_cone.nuisance_pnl), 1.0e-8)
            improvements.append(1.0 - abs(cone.nuisance_pnl) / denom)
        values.append(float(np.mean(improvements)))
    ax.bar(snapshots, values, color=PALETTE.ewr_secondary)
    ax.axhline(0.05, color=PALETTE.kill, linestyle="--", linewidth=1.0)
    ax.set_ylabel("Mean nuisance improvement")
    _set_sparse_xticks(ax, snapshots)
    clean_axis(ax, grid_y=True)


def _plot_target_nuisance_bars(ax: plt.Axes, study: LoadedStudy, snapshot_id: str) -> None:
    thesis_ids = list(context_by_snapshot(study, snapshot_id).snapshot_bundle.thesis_records.keys())
    x = np.arange(len(thesis_ids))
    width = 0.22
    target = [study.forward_attribution[snapshot_id][thesis_id][0].target_pnl for thesis_id in thesis_ids]
    nuisance = [study.forward_attribution[snapshot_id][thesis_id][0].nuisance_pnl for thesis_id in thesis_ids]
    residual = [study.forward_attribution[snapshot_id][thesis_id][0].residual_pnl for thesis_id in thesis_ids]
    ax.bar(x - width, target, width=width, color=PALETTE.accept, label="target")
    ax.bar(x, nuisance, width=width, color=PALETTE.kill, label="nuisance")
    ax.bar(x + width, residual, width=width, color=PALETTE.benchmark, label="residual")
    ax.axhline(0, color=PALETTE.muted, linewidth=0.9)
    ax.set_xticks(x, [_short_thesis_label(thesis_id) for thesis_id in thesis_ids], rotation=18, ha="right")
    ax.set_ylabel("Attributed P&L")
    clean_axis(ax, grid_y=True)
    ax.legend(loc="upper right", ncol=3)


def study_metric(left, right, metric: str) -> str:
    if metric == "menu_jaccard":
        left_set = set(left.snapshot_bundle.menu_instrument_ids)
        right_set = set(right.snapshot_bundle.menu_instrument_ids)
        denom = len(left_set | right_set)
        value = len(left_set & right_set) / denom if denom else 1.0
        return f"{value:.2f}"
    if metric == "global_span_rank":
        rank = np.linalg.matrix_rank(np.asarray(left.snapshot_bundle.payoff_cube.values) - np.asarray(left.snapshot_bundle.payoff_cube.values)[0])
        return f"{rank:.0f}"
    if metric == "jacobian_rank":
        jac = np.asarray([[r.derivatives.get(k, 0.0) for k in ("x", "a", "s", "tau")] for r in left.snapshot_bundle.jacobian_cube.records])
        return f"{np.linalg.matrix_rank(jac):.0f}"
    greek = np.asarray([[r.derivatives.get(k, 0.0) for k in ("x", "xx", "a", "s", "tau")] for r in left.snapshot_bundle.jacobian_cube.records])
    return f"{np.linalg.matrix_rank(greek):.0f}"


def _menu_points(context) -> np.ndarray:
    points = []
    for instrument in context.menu.instruments:
        if instrument.asset_class != "option":
            continue
        strike = float(instrument.metadata["strike"])
        dte = float(instrument.days_to_expiry)
        points.append((dte, strike))
    return np.asarray(points, dtype=float)


def _caption(fig: plt.Figure, text: str) -> None:
    fig.text(0.055, 0.035, fill(text, 155), ha="left", va="bottom", fontsize=7.8, color=PALETTE.text, linespacing=1.35)


def _short_thesis_label(thesis_id: str) -> str:
    labels = {
        "downside_without_vol_shift": "Downside / no vol",
        "vol_repricing_without_spot_crash": "Vol repricing",
        "skew_steepening_flat_atm": "Skew steepening",
        "term_steepening_flat_spot_atm": "Term steepening",
        "downside_no_vol_shift": "Downside / no vol",
        "vol_repricing_no_spot": "Vol repricing",
        "skew_steepening": "Skew steepening",
        "term_steepening": "Term steepening",
    }
    if thesis_id in labels:
        return labels[thesis_id]
    text = thesis_id.replace("_without_", " / no ").replace("_", " ")
    return fill(text.title(), 18)


def _fmt_budget(value: float) -> str:
    if not np.isfinite(value):
        return "n/a"
    if abs(value) >= 1_000_000:
        return f"${value / 1_000_000:.1f}M"
    if abs(value) >= 1_000:
        return f"${value / 1_000:.0f}k"
    return f"${value:.0f}"


def _coerce_float(value: object) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return np.nan


def _sparse_labels(labels: list[str], *, max_labels: int = 8) -> list[str]:
    if len(labels) <= max_labels:
        return labels
    step = max(int(np.ceil(len(labels) / max_labels)), 1)
    sparse = [label if idx % step == 0 or idx == len(labels) - 1 else "" for idx, label in enumerate(labels)]
    return sparse


def _set_sparse_xticks(ax: plt.Axes, labels: list[str], *, max_labels: int = 8, rotation: float = 30.0) -> None:
    ax.set_xticks(np.arange(len(labels)), _sparse_labels(labels, max_labels=max_labels), rotation=rotation, ha="right")


def _currency_formatter() -> FuncFormatter:
    return FuncFormatter(lambda value, _pos: _fmt_budget(float(value)))


def _status_code(status: str) -> int:
    if status == "ACCEPT":
        return 3
    if status == "REROUTE":
        return 1
    if status == "KILL":
        return 2
    return 0


def _fmt(value: float | None) -> str:
    if value is None or not np.isfinite(value):
        return "n/a"
    return f"{value:.2f}"


def _smallest_positive(values: tuple[float, ...]) -> float:
    positives = [float(value) for value in values if float(value) > 1.0e-10]
    return float(min(positives)) if positives else 0.0


def _nan_attr(thesis_id: str):
    from ewr.services.empirical import AttributionResult

    return AttributionResult(thesis_id=thesis_id, target_pnl=np.nan, nuisance_pnl=np.nan, residual_pnl=np.nan, contamination_ratio=np.nan)
