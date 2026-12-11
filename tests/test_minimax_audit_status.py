#!/usr/bin/env python3
"""Tests for the bounded MiniMax audit status probe."""

from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "minimax_audit_status.py"


def load_status_module():
    spec = importlib.util.spec_from_file_location("minimax_grounded_status", SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load minimax_audit_status.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_fixture(
    root: Path,
    *,
    skill_version: str = "0.1.1",
    manifest_version: str = "0.1.1",
    verifier_exit: int = 0,
    include_protocol: bool = True,
) -> None:
    (root / "scripts").mkdir(parents=True)
    (root / "references").mkdir()
    (root / "SKILL.md").write_text(
        f'---\nmetadata:\n  version: "{skill_version}"\n---\n',
        encoding="utf-8",
    )
    (root / "skill.json").write_text(
        json.dumps({"version": manifest_version}),
        encoding="utf-8",
    )
    (root / "scripts" / "verify_package.py").write_text(
        "import sys\n"
        'print("fixture verifier")\n'
        f"raise SystemExit({verifier_exit})\n",
        encoding="utf-8",
    )
    if include_protocol:
        (root / "references" / "audit-convergence.md").write_text(
            "# Fixture protocol\n",
            encoding="utf-8",
        )


class MiniMaxAuditStatusTests(unittest.TestCase):
    def test_packaged_files_and_manifest_entries(self) -> None:
        self.assertTrue(SCRIPT.is_file())
        self.assertTrue((ROOT / "references" / "audit-convergence.md").is_file())
        manifest = json.loads((ROOT / "skill.json").read_text(encoding="utf-8"))
        for relative in (
            "references/audit-convergence.md",
            "scripts/minimax_audit_status.py",
            "tests/test_minimax_audit_status.py",
            "tests/model-evals/2026-12-07-opencode-minimax-m3.1-flash.md",
        ):
            self.assertIn(relative, manifest["required_files"])
        self.assertIn(
            "references/audit-convergence.md",
            manifest["runtime_required_files"],
        )

    def test_status_probe_pass_and_fail_paths(self) -> None:
        module = load_status_module()
        cases = (
            ({}, "pass"),
            ({"manifest_version": "0.1.2"}, "fail"),
            ({"include_protocol": False}, "fail"),
            ({"verifier_exit": 1}, "fail"),
        )
        for overrides, expected in cases:
            with self.subTest(overrides=overrides):
                with tempfile.TemporaryDirectory(prefix="minimax-status-") as temp:
                    base = Path(temp)
                    root = base / "package"
                    root.mkdir()
                    write_fixture(root, **overrides)
                    status = module.build_status(root, base / "work")
                self.assertEqual(status["status"], expected)
                self.assertEqual(status["source"].split(":", 1)[0], "user-observed")
                self.assertEqual(status["evidence_level"], "observed")


if __name__ == "__main__":
    unittest.main()
