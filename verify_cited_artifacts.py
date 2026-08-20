#!/usr/bin/env python3
"""Recompute the artifact IDs cited in the EWR paper from the published artifacts.

Every ID in this repository is a SHA-256 over a *canonicalized JSON payload*
(see src/ewr/registry/hash_utils.py), NOT a SHA-256 of the file's raw bytes.
Running `sha256sum` on an artifact file will therefore NOT match the cited ID.
That is expected and is not evidence of tampering.

Usage:
    python3 verify_cited_artifacts.py

Exits 0 if all cited IDs reproduce, 1 otherwise.
"""
from __future__ import annotations

import hashlib
import json
import sys
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from ewr.registry.hash_utils import stable_sha256  # noqa: E402

ARTIFACTS = ROOT / ".runtime" / "artifacts"
STUDY = "ewr-synthetic-stress-2020-2025"


def _load(rel: str):
    return json.loads((ARTIFACTS / rel).read_text(encoding="utf-8"))


def study_package() -> str:
    """PublicStudyPackageArtifact — src/ewr/services/public_ingestion.py:512"""
    p = _load(f"public_ingestion/{STUDY}/package_artifact.json")
    return stable_sha256(
        {
            "study_id": p["study_id"],
            "snapshot_ids": p["snapshot_ids"],
            "source_artifact_ids": p["source_artifact_ids"],
            # NOTE: absolute path is part of the hashed payload by design.
            "manifest_path": p["manifest_path"],
        }
    )


def flagship_study() -> str:
    """FlagshipStudyArtifact — src/ewr/services/empirical.py (DeterministicFlagshipStudyEngine.run)"""
    d = _load(f"studies/{STUDY}/study_artifacts/flagship_study.json")
    return stable_sha256(
        {
            "snapshot_ids": d["snapshot_ids"],
            "matched_pairs": [x["artifact_id"] for x in d["matched_pairs"]],
            "benchmark_artifacts": [x["artifact_id"] for x in d["benchmark_artifacts"]],
            "failures": [x["artifact_id"] for x in d["failure_artifacts"]],
            "summary_metrics": d["summary_metrics"],
            "pass_flag": d["pass_flag"],
        }
    )


def cache_artifact() -> str:
    """YahooSnapshotCacheArtifact — src/ewr/services/free_source_ingestion.py:333"""
    c = _load("free_ingestion/yahoo-live-spx-daily/yahoo_cache/2026-04-23/cache_artifact.json")
    return stable_sha256(
        {
            "cache_id": c["cache_id"],
            "snapshot_id": c["snapshot_id"],
            "source_artifact_id": c["source_artifact_id"],
            "quote_count": int(c["outputs"]["option_quote_count"]),
        }
    )


def audit_artifact() -> str:
    """yahoo_cache_audit — src/ewr/services/free_data_audit.py:126"""
    a = _load("audits/yahoo-live-spx-daily-2026-04-23/yahoo_cache_audit.json")
    return stable_sha256(
        {
            "audit_id": a["audit_id"],
            "type": "yahoo_cache_audit",
            "cache_id": a["cache_id"],
            "snapshot_ids": [s["snapshot_id"] for s in a["snapshot_summaries"]],
        }
    )


def figure_style_hash() -> str:
    """Figure-book style hash — src/ewr/figures/book.py:51.

    Recomputed from live source, so it also verifies the figure code is unmodified.
    """
    from ewr.figures.builders import build_registry
    from ewr.figures.style import PALETTE

    figdir = ROOT / "src" / "ewr" / "figures"
    source_hashes = {
        name: hashlib.sha256((figdir / name).read_bytes()).hexdigest()
        for name in ("book.py", "builders.py", "captions.py", "style.py", "transforms.py")
    }
    return stable_sha256(
        {
            "palette": asdict(PALETTE),
            "registry": tuple(
                {
                    "key": s.key,
                    "number": s.number,
                    "title": s.title,
                    "section": s.section,
                    "size": s.size,
                }
                for s in build_registry()
            ),
            "source_hashes": source_hashes,
        }
    )


CHECKS = (
    ("Study package", "5d905fde7942", study_package),
    ("Flagship study", "992e4999fc35", flagship_study),
    ("Cache artifact", "69f5bc24dc23755d", cache_artifact),
    ("Audit artifact", "a478e42e64653b05", audit_artifact),
    ("Figure-book style hash", "e64bc3f0655c", figure_style_hash),
)


def main() -> int:
    failures = 0
    for label, cited, fn in CHECKS:
        try:
            got = fn()
        except Exception as exc:  # noqa: BLE001
            print(f"ERROR {label}: {exc}")
            failures += 1
            continue
        if got.startswith(cited):
            print(f"PASS  {label:<24} {cited} -> {got}")
        else:
            print(f"FAIL  {label:<24} cited {cited}, recomputed {got}")
            failures += 1
    print()
    print("All cited artifact IDs reproduce." if not failures else f"{failures} check(s) failed.")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
