#!/usr/bin/env python3
"""Return a bounded health summary for an installed MiniMax audit skill."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


sys.dont_write_bytecode = True


def _read_frontmatter_version(path: Path) -> str | None:
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8", errors="replace")
    match = re.search(r"(?m)^\s+version:\s*[\"']?(\d+\.\d+\.\d+)[\"']?\s*$", text)
    return match.group(1) if match else None


def _read_manifest(root: Path) -> dict[str, Any]:
    path = root / "skill.json"
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def _run_verifier(root: Path, temp_root: Path) -> tuple[bool, str]:
    target = temp_root / "package"
    shutil.copytree(
        root,
        target,
        ignore=shutil.ignore_patterns(
            ".git",
            "__pycache__",
            "PITFALLS.local.md",
            "STRUCTURE.local.md",
        ),
    )
    verifier = target / "scripts" / "verify_package.py"
    if not verifier.is_file():
        return False, "scripts/verify_package.py is missing"

    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    completed = subprocess.run(
        [sys.executable, "-B", str(verifier), "--root", str(target)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        check=False,
    )
    output = (completed.stdout + completed.stderr).strip()
    return completed.returncode == 0, "\n".join(output.splitlines()[-4:])


def build_status(root: Path, temp_root: Path) -> dict[str, Any]:
    skill_version = _read_frontmatter_version(root / "SKILL.md")
    manifest = _read_manifest(root)
    manifest_version = manifest.get("version")
    protocol = root / "references" / "audit-convergence.md"
    verifier_passed, verifier_summary = _run_verifier(root, temp_root)

    warnings: list[str] = []
    if skill_version is None:
        warnings.append("SKILL.md version missing")
    if not isinstance(manifest_version, str) or not manifest_version:
        warnings.append("skill.json version missing")
    elif skill_version != manifest_version:
        warnings.append("SKILL.md and skill.json versions differ")
    if not protocol.is_file():
        warnings.append("audit convergence protocol is missing")

    passed = verifier_passed and not warnings
    return {
        "schema": 1,
        "status": "pass" if passed else "fail",
        "root": str(root),
        "source": "user-observed: OpenCode + MiniMax-M3.1-Flash, 2026-12-07",
        "evidence_level": "observed",
        "version_skill": skill_version,
        "version_manifest": manifest_version,
        "audit_convergence_protocol": protocol.is_file(),
        "verifier": {
            "status": "pass" if verifier_passed else "fail",
            "summary": verifier_summary,
        },
        "warnings": warnings,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--path",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="minimax-grounded-audit package root",
    )
    args = parser.parse_args(argv)
    root = args.path.resolve()
    if not root.is_dir():
        print(json.dumps({"status": "error", "error": f"not a directory: {root}"}))
        return 2
    try:
        with tempfile.TemporaryDirectory(prefix="minimax-grounded-audit-status-") as temp:
            result = build_status(root, Path(temp))
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"status": "error", "error": str(exc)}))
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
