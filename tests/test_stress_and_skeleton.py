from __future__ import annotations

from pathlib import Path

from ewr.reports.paper_skeleton import PaperSkeletonBuilder
from ewr.services.stress_study import StressRegimeSyntheticStudyBuilder


def test_stress_study_snapshot_specs_cover_target_windows() -> None:
    specs = StressRegimeSyntheticStudyBuilder._snapshot_specs()
    assert len(specs) == 30
    assert specs[0].quote_date == "2020-03-02"
    assert specs[-1].quote_date == "2025-04-22"


def test_paper_skeleton_builds_from_stress_study(tmp_path: Path) -> None:
    artifact_root = tmp_path / "artifacts"
    result = StressRegimeSyntheticStudyBuilder(artifact_root).build(study_id="stress-study-test")
    assert result.snapshot_count == 30

    skeleton = PaperSkeletonBuilder(artifact_root).build(study_id="stress-study-test")
    markdown = Path(skeleton.markdown_path).read_text(encoding="utf-8")
    assert "Executable World Resolution SSRN Skeleton" in markdown
    assert "## Abstract" in markdown
    assert "## 2. Theory and Object Definition" in markdown
    assert "Figure Map" in markdown
