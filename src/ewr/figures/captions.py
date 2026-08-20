from __future__ import annotations

from collections.abc import Callable


CaptionBuilder = Callable[[object], str]


def static_caption(text: str) -> CaptionBuilder:
    return lambda _study: text


CAPTIONS: dict[str, CaptionBuilder] = {
    "figure_01_object": static_caption(
        "Figure 1 shows the production object on one representative snapshot. The separation matrix is read as deployable capital required to distinguish world pairs; darker cells indicate more expensive distinctions. The partition ladder and thesis strip show that EWR emits executable governance objects rather than a single score. This matters because the paper’s claim depends on EWR being an upstream operating instrument, not just a diagnostic statistic."
    ),
    "figure_02_flagship": static_caption(
        "Figure 2 compares the highest-divergence matched-date pair with nearly identical menus and identical classical rank diagnostics. Common ordering and common scales allow direct comparison of pairwise capital separation, budget-indexed partitions, tensor spectra, thesis gates, and realized contamination outcomes. The key result is that EWR moves materially where classical span diagnostics are flat, and those changes line up with cleaner or dirtier realized expression. This is the flagship evidence for the primitive."
    ),
    "figure_03_decision_consequence": static_caption(
        "Figure 3 shows how EWR changes thesis governance rather than merely changing a latent geometry object. The scatter and transition matrix should be read thesis by thesis: movement away from the diagonal or off the neutral state indicates a real change in capital-to-isolation or gate state. The result is that materially different EWR states translate into materially different ACCEPT, REROUTE, and KILL outcomes. This matters because the memo is the product."
    ),
    "figure_04_benchmark_defeat": static_caption(
        "Figure 4 compares EWR divergence against the strongest available substitutes on the same matched-date pairs. Points above the 45-degree line indicate that EWR changes more than the benchmark stack; the dot plot shows how often benchmark families recover the same governance flips. The result is benchmark substitution failure in the regime that matters. This matters because a new primitive is only justified if simpler substitutes do not reproduce its decisions."
    ),
    "figure_05_contamination": static_caption(
        "Figure 5 contrasts solve-time contamination control against no-cone or post-hoc alternatives. Lower nuisance ratios and positive improvement bars indicate cleaner realized expression for similar or slightly higher capital costs. The result is that putting the contamination cap inside the feasible set changes actual realized outcomes, not just tidy portfolio summaries. This matters because the implementation choice is central to whether EWR is operationally real."
    ),
    "figure_06_stress": static_caption(
        "Figure 6 tracks menu richness, classical rank, tensor tail strength, and partition coarsening through the study dates. The upper panel should be read as the usual menu diagnostic; the lower panel as executable resolution under the same menu. The result is stress coarsening without contract loss: installed resolution can collapse while contract counts and rank remain comparatively stable. This matters because it separates abundance of contracts from separability of worlds."
    ),
    "figure_07_stability": static_caption(
        "Figure 7 summarizes stability and identification diagnostics across snapshots. Higher chart-label agreement and lower partition edit distance or quote-instability are better; the dashed thresholds mark the registered pass boundaries. The result is that the synthetic study remains stably identified while making the thresholds explicit. This matters because a hostile reader must see both the object and the conditions under which the system would refuse to identify it."
    ),
    "figure_08_governance": static_caption(
        "Figure 8 renders the institutional surface of the system: gate frequencies across dates and memo-level findings for the selected snapshot. The heatmap should be read by thesis and date; the memo excerpt shows the exact language the system would hand to an institutional user. The result is that EWR produces an operational governance artifact rather than a hidden optimization output. This matters because the memo, not the chart, is the endpoint product."
    ),
    "figure_a1_matrix_library": static_caption(
        "Appendix Figure A1 shows the full pairwise capital-separation matrix library across snapshots. All heatmaps use the same ordering and color normalization. The result is a library view of how separability deforms through time. This matters because the flagship pair is not isolated from the broader matrix behavior."
    ),
    "figure_a2_partition_atlas": static_caption(
        "Appendix Figure A2 shows executable partitions across the budget ladder for every snapshot. Colors indicate component membership within a snapshot rather than persistent world identity across snapshots. The result is a compact view of how budget opens or fails to open distinctions. This matters because budget-indexed refinement is one of the primitive’s main emitted objects."
    ),
    "figure_a3_matched_gallery": static_caption(
        "Appendix Figure A3 summarizes the full matched-date gallery. Each point is a matched pair satisfying the flat-rank criterion, with annotations for the most divergent examples. The result is that the flagship pair sits inside a broader matched-pair distribution rather than standing alone. This matters because the claim is about a class of regimes, not a single anecdote."
    ),
    "figure_a4_menu_expansion": static_caption(
        "Appendix Figure A4 ranks executable menu blocks by marginal contribution to resolution. Larger upward steps indicate stronger blind-subspace reduction, acceptance gain, or pairwise-cost improvement. The result is an interpretable expansion path rather than a generic larger-is-better menu argument. This matters because it turns menu growth into a measured intervention."
    ),
    "figure_a5_failure_rules": static_caption(
        "Appendix Figure A5 reports falsification and failure-rule metrics against their registered thresholds. A rule clears when the metric stays on the safe side of the threshold; triggered hard kills would appear beyond the line. The result is an explicit view of how close the study sits to failure. This matters because failure artifacts are first-class outputs."
    ),
    "figure_a6_lineage": static_caption(
        "Appendix Figure A6 shows the public-source lineage and validation surface for the study package. Source hashes are abbreviated for display but remain exact in the persisted artifacts. The result is a transparent path from source files to validated study package. This matters because reproducibility and auditability are part of the empirical claim."
    ),
    "figure_a7_memo_book": static_caption(
        "Appendix Figure A7 presents reduced memo pages for all snapshots in the study. The reader should scan the headlines and state summaries first, then the key findings lines. The result is a compact archive of how the system would communicate changing market states to an institutional user. This matters because memo output is the primary artifact."
    ),
}
