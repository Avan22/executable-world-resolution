from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages

from ewr.figures.builders import FigureSpec, build_registry
from ewr.figures.style import PALETTE, apply_style
from ewr.figures.transforms import LoadedStudy, load_study
from ewr.registry.hash_utils import stable_sha256


@dataclass(frozen=True)
class FigureOutputRecord:
    key: str
    number: str
    title: str
    section: str
    pdf_path: str
    png_path: str
    caption_path: str


@dataclass(frozen=True)
class FigureBuildResult:
    study_id: str
    output_root: str
    book_pdf_path: str
    manifest_path: str
    style_hash: str
    figure_outputs: tuple[FigureOutputRecord, ...]


class FigureBookBuilder:
    def __init__(self, artifact_root: str | Path) -> None:
        self.artifact_root = Path(artifact_root).resolve()

    def build(self, study_id: str, output_root: str | Path | None = None) -> FigureBuildResult:
        study = load_study(self.artifact_root, study_id)
        registry = build_registry()
        source_hashes = _figure_source_hashes()
        style_hash = stable_sha256(
            {
                "palette": asdict(PALETTE),
                "registry": tuple(
                    {
                        "key": spec.key,
                        "number": spec.number,
                        "title": spec.title,
                        "section": spec.section,
                        "size": spec.size,
                    }
                    for spec in registry
                ),
                "source_hashes": source_hashes,
            }
        )

        root = (
            Path(output_root).resolve()
            if output_root is not None
            else (self.artifact_root / "figure_outputs" / study_id).resolve()
        )
        main_root = root / "main"
        appendix_root = root / "appendix"
        captions_root = root / "captions"
        book_root = root / "book"
        for path in (root, main_root, appendix_root, captions_root, book_root):
            path.mkdir(parents=True, exist_ok=True)

        outputs: list[FigureOutputRecord] = []
        book_pdf_path = book_root / "EWR_figure_book.pdf"
        with PdfPages(book_pdf_path) as pdf:
            cover = self._cover_page(study, registry, style_hash)
            pdf.savefig(cover)
            plt.close(cover)

            contents = self._contents_page(registry)
            pdf.savefig(contents)
            plt.close(contents)

            divider = self._section_page("Main Paper Figures", "Flagship evidence, decision consequence, benchmark defeat.")
            pdf.savefig(divider)
            plt.close(divider)

            for spec in registry:
                if spec.section == "appendix" and not any(record.section == "appendix" for record in outputs):
                    divider = self._section_page(
                        "Appendix Figures",
                        "Full matrix library, matched-date gallery, menu expansion, lineage, and memo artifacts.",
                    )
                    pdf.savefig(divider)
                    plt.close(divider)
                if spec.key == "figure_a5_failure_rules":
                    divider = self._section_page(
                        "Stability and Falsification",
                        "Registered kill rules, validation evidence, and failure-state outputs.",
                    )
                    pdf.savefig(divider)
                    plt.close(divider)

                section_root = main_root if spec.section == "main" else appendix_root
                figure, output = self._render_and_save(study, spec, section_root, captions_root)
                outputs.append(output)
                pdf.savefig(figure)
                plt.close(figure)

        manifest_payload = {
            "study_id": study_id,
            "artifact_root": str(self.artifact_root),
            "output_root": str(root),
            "book_pdf_path": str(book_pdf_path),
            "style_hash": style_hash,
            "source_hashes": source_hashes,
            "study_pass_flag": study.flagship.pass_flag,
            "matched_pair_count": len(study.matched_pairs),
            "figure_outputs": [asdict(record) for record in outputs],
        }
        manifest_payload["manifest_sha256"] = stable_sha256(manifest_payload)
        manifest_path = root / "figure_manifest.json"
        manifest_path.write_text(
            json.dumps(manifest_payload, indent=2, sort_keys=True),
            encoding="utf-8",
        )

        return FigureBuildResult(
            study_id=study_id,
            output_root=str(root),
            book_pdf_path=str(book_pdf_path),
            manifest_path=str(manifest_path),
            style_hash=style_hash,
            figure_outputs=tuple(outputs),
        )

    def _render_and_save(
        self,
        study: LoadedStudy,
        spec: FigureSpec,
        section_root: Path,
        captions_root: Path,
    ) -> tuple[plt.Figure, FigureOutputRecord]:
        figure = spec.render(study)
        stem = f"{spec.number.lower().replace(' ', '_').replace('.', '')}_{spec.key}"
        pdf_path = section_root / f"{stem}.pdf"
        png_path = section_root / f"{stem}.png"
        caption_path = captions_root / f"{stem}.txt"
        caption = self._caption_from_figure(figure)
        figure.savefig(pdf_path)
        figure.savefig(png_path, dpi=240)
        caption_path.write_text(caption, encoding="utf-8")
        return figure, FigureOutputRecord(
            key=spec.key,
            number=spec.number,
            title=spec.title,
            section=spec.section,
            pdf_path=str(pdf_path),
            png_path=str(png_path),
            caption_path=str(caption_path),
        )

    @staticmethod
    def _caption_from_figure(figure: plt.Figure) -> str:
        texts = [text.get_text().strip() for text in figure.texts if text.get_text().strip()]
        return texts[-1] if texts else ""

    def _cover_page(self, study: LoadedStudy, registry: tuple[FigureSpec, ...], style_hash: str) -> plt.Figure:
        apply_style()
        figure = plt.figure(figsize=(11, 8.5))
        axis = figure.add_subplot(111)
        axis.axis("off")

        figure.text(
            0.08,
            0.88,
            "Executable World Resolution",
            fontsize=28,
            family="STIXGeneral",
            fontweight="semibold",
            color=PALETTE.text,
            ha="left",
        )
        figure.text(
            0.08,
            0.82,
            "Figure Book",
            fontsize=17,
            color=PALETTE.muted,
            ha="left",
        )
        figure.text(
            0.08,
            0.72,
            "\n".join(
                [
                    f"Study id: {study.study_id}",
                    f"Snapshots: {len(study.contexts)}",
                    f"Matched pairs: {len(study.matched_pairs)}",
                    f"Flagship pass: {study.flagship.pass_flag}",
                    f"Hero pair: {study.best_pair.left_snapshot_id} vs {study.best_pair.right_snapshot_id}",
                    f"Style hash: {style_hash[:12]}",
                    f"Figure count: {len(registry)}",
                ]
            ),
            fontsize=11,
            color=PALETTE.text,
            ha="left",
            va="top",
            linespacing=1.8,
        )

        motif = figure.add_axes([0.60, 0.18, 0.28, 0.58])
        motif.set_axis_off()
        grid = np.array(
            [
                [0.10, 0.22, 0.45, 0.72],
                [0.12, 0.28, 0.58, 0.88],
                [0.08, 0.19, 0.42, 0.67],
                [0.04, 0.11, 0.25, 0.43],
            ]
        )
        motif.imshow(grid, cmap="Blues", aspect="auto")
        motif.plot([0, 1, 2, 3], [3.2, 2.0, 1.1, 0.5], color=PALETTE.accent, linewidth=2.0)
        motif.plot([0, 1, 2, 3], [3.0, 2.5, 1.8, 1.2], color=PALETTE.ewr_primary, linewidth=2.6)

        figure.text(
            0.08,
            0.11,
            "Deterministic export from persisted EWR study artifacts. Main-paper figures precede appendix, then falsification and failure outputs.",
            fontsize=9.5,
            color=PALETTE.muted,
            ha="left",
        )
        return figure

    def _contents_page(self, registry: tuple[FigureSpec, ...]) -> plt.Figure:
        apply_style()
        figure = plt.figure(figsize=(11, 8.5))
        axis = figure.add_subplot(111)
        axis.axis("off")
        figure.text(0.08, 0.90, "Contents", fontsize=24, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)

        y = 0.82
        current_section = None
        for spec in registry:
            if spec.section != current_section:
                current_section = spec.section
                section_title = "Main Paper Figures" if current_section == "main" else "Appendix Figures"
                figure.text(0.08, y, section_title, fontsize=13, color=PALETTE.ewr_primary, fontweight="semibold")
                y -= 0.045
            figure.text(0.10, y, spec.number, fontsize=10.5, color=PALETTE.text)
            figure.text(0.24, y, spec.title, fontsize=10.5, color=PALETTE.text)
            y -= 0.041
        return figure

    def _section_page(self, title: str, subtitle: str) -> plt.Figure:
        apply_style()
        figure = plt.figure(figsize=(11, 8.5))
        axis = figure.add_subplot(111)
        axis.axis("off")
        figure.text(0.08, 0.62, title, fontsize=28, family="STIXGeneral", fontweight="semibold", color=PALETTE.text)
        figure.text(0.08, 0.55, subtitle, fontsize=12, color=PALETTE.muted)
        line = figure.add_axes([0.08, 0.50, 0.84, 0.01])
        line.plot([0, 1], [0.5, 0.5], color=PALETTE.grid, linewidth=1.1)
        line.set_axis_off()
        return figure


def _figure_source_hashes() -> dict[str, str]:
    root = Path(__file__).resolve().parent
    names = ("book.py", "builders.py", "captions.py", "style.py", "transforms.py")
    hashes: dict[str, str] = {}
    for name in names:
        path = root / name
        hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes
