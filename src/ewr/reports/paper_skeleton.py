from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ewr.figures.transforms import load_study


@dataclass(frozen=True)
class PaperSkeletonBuildResult:
    study_id: str
    output_root: str
    markdown_path: str


class PaperSkeletonBuilder:
    def __init__(self, artifact_root: str | Path) -> None:
        self.artifact_root = Path(artifact_root).resolve()

    def build(
        self,
        *,
        study_id: str,
        output_root: str | Path | None = None,
        real_study_ids: tuple[str, ...] = (),
    ) -> PaperSkeletonBuildResult:
        study = load_study(self.artifact_root, study_id, require_matched_pairs=False)
        real_studies = [load_study(self.artifact_root, item, require_matched_pairs=False) for item in real_study_ids]
        root = (
            Path(output_root).resolve()
            if output_root is not None
            else (self.artifact_root / "report_outputs" / "paper_skeleton").resolve()
        )
        root.mkdir(parents=True, exist_ok=True)
        markdown_path = root / "EWR_ssrn_skeleton.md"
        markdown_path.write_text(self._build_markdown(study, tuple(real_studies)), encoding="utf-8")
        return PaperSkeletonBuildResult(
            study_id=study_id,
            output_root=str(root),
            markdown_path=str(markdown_path),
        )

    @staticmethod
    def _build_markdown(study, real_studies: tuple) -> str:
        real_lines = []
        for real in real_studies:
            real_lines.append(
                f"- `{real.study_id}`: matched_pairs=`{int(real.flagship.summary_metrics['matched_pair_count'])}`, "
                f"hard_fails=`{int(real.flagship.summary_metrics['hard_fail_count'])}`, "
                f"pass_flag=`{real.flagship.pass_flag}`"
            )
        if not real_lines:
            real_lines.append("- No real-data study included in this skeleton build.")
        return "\n".join(
            [
                "# Executable World Resolution SSRN Skeleton",
                "",
                "## Title Page",
                "- Working title: `Executable World Resolution: Capital Separation Under Real Menus and Frictions`",
                "- Subtitle: `A pre-forecast governance instrument for executable thesis identification`",
                "",
                "## Abstract",
                "- Lead with the capital separation function `κ_t,H(ω,ω')` as the primitive.",
                f"- State the flagship synthetic result immediately: max EWR divergence `{study.flagship.summary_metrics['max_ewr_divergence']}`, benchmark divergence `{study.flagship.summary_metrics['max_benchmark_divergence']}`, excess divergence `{study.flagship.summary_metrics['max_excess_divergence']}`.",
                "- State that classical completeness is the frictionless limiting case.",
                "- State the provenance split explicitly: synthetic flagship plus free-source real-data audit.",
                "- Figure assignment: `Figure 2` flagship matched-date plate.",
                "",
                "## 1. Introduction",
                "- Claim: the missing object upstream of forecasting is executable world separability under real constraints.",
                "- Claim: signal quality and payoff span do not answer whether a thesis is executable cleanly now.",
                "- Claim: the institutional endpoint is a memo that accepts, reroutes, kills, or leaves unidentified a research thesis.",
                "- Figure assignment: `Figure 1` object stack.",
                "",
                "## 2. Theory and Object Definition",
                "### 2.1 Capital Separation Function",
                "- Define pairwise minimum deployable capital under the admissible set.",
                "- State pairwise object, tensor, partition, and thesis-gate hierarchy.",
                "- Figure assignment: pairwise matrix inset from `Figure 1`.",
                "",
                "### 2.2 Frictionless Limiting Case",
                "- Show that with zero frictions, unconstrained financing, and complete menus, EWR collapses toward classical completeness/rank objects.",
                "- Show exactly what information is lost once frictions and admissibility return.",
                "- No new figure required; keep this theorem/proposition-heavy.",
                "",
                "### 2.3 Contamination as an Admissibility Condition",
                "- State the nuisance cone and nuisance-pair cap inside the feasible set.",
                "- Explain why post-hoc purity screening is not equivalent.",
                "- Figure assignment: `Figure 5` contamination-cap implementation.",
                "",
                "## 3. System Construction",
                "### 3.1 Observable Atlas and World Completion",
                "- Define `x, a, s, tau` and deterministic completion.",
                "- State identification and UNIDENTIFIED logic.",
                "- Figure assignment: `Figure 7` atlas stability and identification.",
                "",
                "### 3.2 Instrument Menu and Admissible Set",
                "- State SPX/SPXW + ES first-domain build, quality screens, financing, margin, and concentration caps.",
                "- Explicitly note the root-distinction fix for `SPX` vs `SPXW` contracts.",
                "",
                "### 3.3 Optimization Stack",
                "- LP for pairwise separation, SOCP for thesis isolation, memo as endpoint artifact.",
                "",
                "## 4. Data and Provenance",
                "- Synthetic flagship study:",
                f"  - `{study.study_id}` with `{len(study.contexts)}` dated snapshots and `{int(study.flagship.summary_metrics['matched_pair_count'])}` matched pairs.",
                "- Real-data free-source audit:",
                *real_lines,
                "- Make clear that free sources are not claimed equivalent to DataShop.",
                "",
                "## 5. Empirical Design",
                "### 5.1 Matched-Date Study",
                "- Same-menu, same classical-rank, different EWR.",
                "- Pre-register exact divergence and falsification thresholds.",
                "- Figure assignment: `Figure 2` and `Figure 4`.",
                "",
                "### 5.2 Realized Contamination Evaluation",
                "- Compare cone portfolios to no-cone portfolios on realized nuisance-to-target decomposition.",
                "- Figure assignment: `Figure 3` and `Figure 5`.",
                "",
                "### 5.3 Stability, Failure States, and Kill Rules",
                "- Report all seven hard kills and first-class failure artifacts.",
                "- Figure assignment: `Figure 7` plus appendix failure plates.",
                "",
                "## 6. Results",
                "### 6.1 Flagship Synthetic Result",
                "- Lead subsection with the matched-date plate.",
                "- Then benchmark defeat, contamination improvement, and governance consequence.",
                "",
                "### 6.2 Free-Source Real Data Status",
                "- Show LEAN archive density limits and Yahoo history constraint separately.",
                "- Treat the data bottleneck as a finding, not a footnote.",
                "",
                "## 7. Benchmarks, Ablations, and Falsification",
                "- Strong benchmark stack only: span rank, Jacobian rank, Greek rank, no-cone, naive friction, pairwise proxy.",
                "- Appendix carries full ablations and failure-state plates.",
                "",
                "## 8. Limitations",
                "- Synthetic flagship is not a substitute for dense official historical chain data.",
                "- Free-source real-data bridge proves architecture and honest failure handling, not full external validity.",
                "- Historical Yahoo study requires persistent collection over time because only same-day live chain snapshots are free.",
                "",
                "## 9. Conclusion",
                "- Frame EWR as the missing pre-forecast governance layer.",
                "- State that the memo is the product and failure states are valid outputs.",
                "- End with the free-data bottleneck honestly and the collection path forward.",
                "",
                "## Figure Map",
                "- `Figure 1`: object stack and core emitted objects.",
                "- `Figure 2`: flagship matched-date plate.",
                "- `Figure 3`: decision consequence and realized cleanliness.",
                "- `Figure 4`: benchmark defeat.",
                "- `Figure 5`: contamination cone inside the feasible set.",
                "- `Figure 6`: stress coarsening without contract loss.",
                "- `Figure 7`: atlas stability and identification.",
                "- `Figure 8`: governance artifact and memo surface.",
                "- `Appendix A1-A14`: full matrices, partitions, matched-pair gallery, ablations, failure artifacts, lineage.",
                "",
            ]
        ) + "\n"
