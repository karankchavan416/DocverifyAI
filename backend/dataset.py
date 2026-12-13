#!/usr/bin/env python3
"""
DocVerify - Safe Dataset Manifest Loader & Path Validator
Reads SIDTD split CSV manifests without modifying files or dataset images,
explicitly verifying whether each referenced image path exists on disk.
"""

import csv
from pathlib import Path
from typing import Dict, Any, List, Optional

from backend.config import DATASET_DIR


def load_and_validate_manifest(
    manifest_path: Path,
    dataset_root: Path = DATASET_DIR,
    allow_upstream_prefix_mapping: bool = False,
) -> Dict[str, Any]:
    """
    Loads a CSV manifest and checks whether each referenced image exists on disk.

    Does not rewrite manifest files or move/rename dataset images.
    """
    manifest_file = Path(manifest_path)
    if not manifest_file.exists():
        raise FileNotFoundError(f"Manifest file not found: {manifest_file}")

    resolved: List[Dict[str, Any]] = []
    missing: List[Dict[str, Any]] = []

    with manifest_file.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for idx, row in enumerate(reader, start=1):
            raw_rel = (row.get("image_path") or "").strip()
            candidate = dataset_root / raw_rel
            mapped_from_upstream = False

            if not candidate.exists() and allow_upstream_prefix_mapping and raw_rel.startswith("templates/"):
                mapped_candidate = dataset_root / raw_rel.replace("templates/", "template/", 1)
                if mapped_candidate.exists():
                    candidate = mapped_candidate
                    mapped_from_upstream = True

            entry = {
                "row_index": idx,
                "raw_image_path": raw_rel,
                "resolved_path": candidate if candidate.exists() else None,
                "mapped_from_upstream_prefix": mapped_from_upstream,
                "label": row.get("label"),
                "label_name": row.get("label_name"),
                "class_name": row.get("class_name"),
            }
            if candidate.exists():
                resolved.append(entry)
            else:
                missing.append(entry)

    return {
        "manifest_path": manifest_file,
        "total_rows": len(resolved) + len(missing),
        "resolved_count": len(resolved),
        "missing_count": len(missing),
        "resolved": resolved,
        "missing": missing,
    }
