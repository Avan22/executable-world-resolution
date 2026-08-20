from __future__ import annotations

import json
from pathlib import Path

from ewr.figures.book import FigureBookBuilder
from ewr.services.demo_study import SyntheticPublicStudyBuilder


def test_figure_book_builds_from_demo_study(tmp_path: Path) -> None:
    artifact_root = tmp_path / "artifacts"
    study_id = "ewr-demo-figures"

    SyntheticPublicStudyBuilder(artifact_root).build(study_id=study_id)
    result = FigureBookBuilder(artifact_root).build(study_id=study_id)

    assert Path(result.book_pdf_path).exists()
    assert Path(result.manifest_path).exists()
    manifest = json.loads(Path(result.manifest_path).read_text(encoding="utf-8"))
    assert manifest["study_id"] == study_id
    assert manifest["study_pass_flag"] is True
    assert len(result.figure_outputs) == 15
    assert any(record.section == "main" for record in result.figure_outputs)
    assert any(record.section == "appendix" for record in result.figure_outputs)
    assert all(Path(record.pdf_path).exists() for record in result.figure_outputs)
    assert all(Path(record.png_path).exists() for record in result.figure_outputs)
    assert all(Path(record.caption_path).exists() for record in result.figure_outputs)
