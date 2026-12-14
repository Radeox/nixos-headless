"""
Unit tests for sdd_helper.py
"""

import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from skills.sdd.scripts import sdd_helper


class TestSDDHelper(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.specs_dir = Path(self.test_dir) / "specs"
        self.tests_dir = Path(self.test_dir) / "tests"
        self.specs_dir.mkdir(parents=True, exist_ok=True)
        self.tests_dir.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        shutil.rmtree(self.test_dir)

    def test_frontmatter_parse_and_serialize(self):
        sample = """---
id: SPEC-001
title: Sample Title
status: draft
created_at: 2026-11-03
completed_at: null
test_files:
  - tests/test_one.py
---

# Body
Content here.
"""
        spec_file = self.specs_dir / "SPEC-001-sample.md"
        spec_file.write_text(sample, encoding="utf-8")

        meta, body = sdd_helper.parse_frontmatter(spec_file)
        self.assertEqual(meta["id"], "SPEC-001")
        self.assertEqual(meta["title"], "Sample Title")
        self.assertEqual(meta["status"], "draft")
        self.assertEqual(meta["test_files"], ["tests/test_one.py"])
        self.assertIn("# Body", body)

        serialized = sdd_helper.serialize_frontmatter(meta)
        self.assertIn("id: SPEC-001", serialized)
        self.assertIn("- tests/test_one.py", serialized)

    def test_compute_next_id(self):
        # Empty specs dir
        specs = sdd_helper.get_all_specs(self.specs_dir)
        self.assertEqual(sdd_helper.compute_next_id(specs), "SPEC-001")

        # Create SPEC-001 and SPEC-004
        (self.specs_dir / "SPEC-001-a.md").write_text("---\nid: SPEC-001\nstatus: approved\n---\n")
        (self.specs_dir / "SPEC-004-b.md").write_text("---\nid: SPEC-004\nstatus: draft\n---\n")

        specs = sdd_helper.get_all_specs(self.specs_dir)
        self.assertEqual(sdd_helper.compute_next_id(specs), "SPEC-005")

    def test_cmd_new_approve_and_close(self):
        # Create new spec with supersedes
        args_new = type("Args", (), {
            "dir": str(self.specs_dir),
            "title": "User Authentication",
            "id": None,
            "supersedes": "SPEC-000",
        })()
        ret = sdd_helper.cmd_new(args_new)
        self.assertEqual(ret, 0)

        created_file = self.specs_dir / "SPEC-001-user-authentication.md"
        self.assertTrue(created_file.exists())
        meta, body = sdd_helper.parse_frontmatter(created_file)
        self.assertEqual(meta["id"], "SPEC-001")
        self.assertEqual(meta["status"], "draft")
        self.assertEqual(meta["supersedes"], "SPEC-000")
        # Verify expanded template sections are present
        self.assertIn("### 2.1 Functional Requirements", body)
        self.assertIn("### 2.2 Data Models, Schemas & Contracts", body)
        self.assertIn("### 2.3 Edge Cases & Error Handling", body)
        self.assertIn("## 5. Verification & Test Strategy", body)

        # Approve spec
        args_approve = type("Args", (), {
            "dir": str(self.specs_dir),
            "id": "SPEC-001",
        })()
        ret_approve = sdd_helper.cmd_approve(args_approve)
        self.assertEqual(ret_approve, 0)
        meta_approved, _ = sdd_helper.parse_frontmatter(created_file)
        self.assertEqual(meta_approved["status"], "approved")

        # Close spec
        checkpoint_path = Path(self.test_dir) / ".sdd_test_checkpoint.json"
        with patch.object(sdd_helper, "CHECKPOINT_FILE", str(checkpoint_path)):
            args_close = type("Args", (), {
                "dir": str(self.specs_dir),
                "id": "SPEC-001",
                "tests": ["tests/test_auth.py"]
            })()
            ret_close = sdd_helper.cmd_close(args_close)
            self.assertEqual(ret_close, 0)

        meta_closed, _ = sdd_helper.parse_frontmatter(created_file)
        self.assertEqual(meta_closed["status"], "completed")
        self.assertIsNotNone(meta_closed["completed_at"])
        self.assertIn("tests/test_auth.py", meta_closed["test_files"])

    def test_test_and_spec_immutability_freeze_and_check(self):
        # Create and approve SPEC-001
        spec_file = self.specs_dir / "SPEC-001-feature.md"
        spec_file.write_text("---\nid: SPEC-001\ntitle: \"Feature\"\nstatus: approved\n---\n\n# SPEC-001: Feature\nOriginal body.\n")

        test_file = self.tests_dir / "test_example.py"
        test_file.write_text("def test_dummy(): pass\n")

        checkpoint_path = Path(self.test_dir) / ".sdd_test_checkpoint.json"

        with patch.object(sdd_helper, "CHECKPOINT_FILE", str(checkpoint_path)):
            args_freeze = type("Args", (), {
                "dir": str(self.tests_dir),
                "specs_dir": str(self.specs_dir),
                "spec": "SPEC-001",
                "force": False,
                "commit": False,
            })()
            ret_freeze = sdd_helper.cmd_freeze_tests(args_freeze)
            self.assertEqual(ret_freeze, 0)
            self.assertTrue(checkpoint_path.exists())

            # Check tests and spec when unmodified -> passes (ret 0)
            args_check = type("Args", (), {"dir": str(self.tests_dir)})()
            ret_check = sdd_helper.cmd_check_tests(args_check)
            self.assertEqual(ret_check, 0)

            # Modify the test file -> should detect violation (ret 1)
            test_file.write_text("def test_dummy_modified(): pass\n")
            ret_tampered_test = sdd_helper.cmd_check_tests(args_check)
            self.assertEqual(ret_tampered_test, 1)

            # Restore test file, modify spec file -> should detect spec violation in check-tests AND close
            test_file.write_text("def test_dummy(): pass\n")
            spec_file.write_text("---\nid: SPEC-001\ntitle: \"Feature\"\nstatus: approved\n---\n\n# SPEC-001: Feature\nTampered body!\n")
            ret_tampered_spec = sdd_helper.cmd_check_tests(args_check)
            self.assertEqual(ret_tampered_spec, 1)

            args_close = type("Args", (), {
                "dir": str(self.specs_dir),
                "id": "SPEC-001",
                "tests": ["tests/test_example.py"]
            })()
            ret_close_tampered = sdd_helper.cmd_close(args_close)
            self.assertEqual(ret_close_tampered, 1)

            # Restore spec file -> close succeeds
            spec_file.write_text("---\nid: SPEC-001\ntitle: \"Feature\"\nstatus: approved\n---\n\n# SPEC-001: Feature\nOriginal body.\n")
            ret_close_ok = sdd_helper.cmd_close(args_close)
            self.assertEqual(ret_close_ok, 0)

    @patch("subprocess.run")
    def test_verify_clean(self, mock_run):
        # Case 1: Clean tree
        mock_run.return_value = type("ProcessResult", (), {
            "returncode": 0,
            "stdout": "",
            "stderr": ""
        })()
        args = type("Args", (), {"dir": None})()
        self.assertEqual(sdd_helper.cmd_verify_clean(args), 0)

        # Case 2: Dirty tree
        mock_run.return_value = type("ProcessResult", (), {
            "returncode": 0,
            "stdout": " M file.py\n?? untracked.py\n",
            "stderr": ""
        })()
        self.assertEqual(sdd_helper.cmd_verify_clean(args), 1)

    @patch("subprocess.run")
    def test_cmd_new_with_verify_clean(self, mock_run):
        # Dirty tree -> cmd_new should fail if verify_clean is True
        mock_run.return_value = type("ProcessResult", (), {
            "returncode": 0,
            "stdout": " M modified.py\n",
            "stderr": ""
        })()
        args_dirty = type("Args", (), {
            "dir": str(self.specs_dir),
            "title": "Dirty Feature",
            "id": None,
            "verify_clean": True,
        })()
        ret = sdd_helper.cmd_new(args_dirty)
        self.assertEqual(ret, 1)

        # Clean tree -> cmd_new succeeds
        mock_run.return_value = type("ProcessResult", (), {
            "returncode": 0,
            "stdout": "",
            "stderr": ""
        })()
        ret_clean = sdd_helper.cmd_new(args_dirty)
        self.assertEqual(ret_clean, 0)
        self.assertTrue((self.specs_dir / "SPEC-001-dirty-feature.md").exists())

    @patch("subprocess.run")
    def test_cmd_freeze_tests_with_commit(self, mock_run):
        mock_run.return_value = type("ProcessResult", (), {
            "returncode": 0,
            "stdout": "[main 12345] test: commit",
            "stderr": ""
        })()

        spec_file = self.specs_dir / "SPEC-001-feature.md"
        spec_file.write_text("---\nid: SPEC-001\ntitle: \"Feature\"\nstatus: approved\n---\n")

        test_file = self.tests_dir / "test_example.py"
        test_file.write_text("def test_dummy(): pass\n")

        checkpoint_path = Path(self.test_dir) / ".sdd_test_checkpoint.json"
        with patch.object(sdd_helper, "CHECKPOINT_FILE", str(checkpoint_path)):
            args = type("Args", (), {
                "dir": str(self.tests_dir),
                "specs_dir": str(self.specs_dir),
                "force": False,
                "commit": True,
                "spec": "SPEC-001",
                "message": None
            })()
            ret = sdd_helper.cmd_freeze_tests(args)
            self.assertEqual(ret, 0)

            # Check that subprocess.run was called for git add and git commit scoped to tests_dir
            calls = mock_run.call_args_list
            self.assertTrue(any("git" in c[0][0] and "add" in c[0][0] for c in calls))
            self.assertTrue(any(
                "git" in c[0][0]
                and "commit" in c[0][0]
                and "test(SPEC-001): add failing tests and freeze checkpoint" in c[0][0]
                and "--" in c[0][0]
                for c in calls
            ))

    def test_frontmatter_quoted_hash(self):
        sample = """---
id: SPEC-001
title: "Fix issue #42 in parser"
status: draft # inline comment should still be stripped
---

# Body
"""
        spec_file = self.specs_dir / "SPEC-001-hash.md"
        spec_file.write_text(sample, encoding="utf-8")

        meta, _ = sdd_helper.parse_frontmatter(spec_file)
        self.assertEqual(meta["title"], "Fix issue #42 in parser")
        self.assertEqual(meta["status"], "draft")

    def test_snapshot_ignores_cache_artifacts(self):
        spec_file = self.specs_dir / "SPEC-001-feature.md"
        spec_file.write_text("---\nid: SPEC-001\ntitle: \"Feature\"\nstatus: approved\n---\n")

        test_file = self.tests_dir / "test_example.py"
        test_file.write_text("def test_dummy(): pass\n")

        checkpoint_path = Path(self.test_dir) / ".sdd_test_checkpoint.json"
        with patch.object(sdd_helper, "CHECKPOINT_FILE", str(checkpoint_path)):
            args_freeze = type("Args", (), {
                "dir": str(self.tests_dir),
                "specs_dir": str(self.specs_dir),
                "spec": "SPEC-001",
                "force": False,
                "commit": False,
            })()
            self.assertEqual(sdd_helper.cmd_freeze_tests(args_freeze), 0)

            # Simulate Python / pytest generating cache files during test run
            pycache_dir = self.tests_dir / "__pycache__"
            pycache_dir.mkdir(exist_ok=True)
            (pycache_dir / "test_example.cpython-314.pyc").write_bytes(b"bytecode")
            pytest_cache = self.tests_dir / ".pytest_cache"
            pytest_cache.mkdir(exist_ok=True)
            (pytest_cache / "README.md").write_text("cache")

            args_check = type("Args", (), {"dir": str(self.tests_dir)})()
            self.assertEqual(sdd_helper.cmd_check_tests(args_check), 0)

    def test_check_deps_and_list(self):
        (self.specs_dir / "SPEC-001-base.md").write_text(
            "---\nid: SPEC-001\ntitle: \"Base\"\nstatus: approved\ndepends_on: []\n---\n"
        )
        (self.specs_dir / "SPEC-002-child.md").write_text(
            "---\nid: SPEC-002\ntitle: \"Child\"\nstatus: approved\ndepends_on:\n  - SPEC-001\n---\n"
        )

        # SPEC-002 is blocked by SPEC-001 (not completed yet)
        self.assertEqual(
            sdd_helper.cmd_check_deps(type("Args", (), {"dir": str(self.specs_dir), "id": "SPEC-002"})()),
            1,
        )
        # SPEC-001 has no deps and is approved -> ready
        self.assertEqual(
            sdd_helper.cmd_check_deps(type("Args", (), {"dir": str(self.specs_dir), "id": "SPEC-001"})()),
            0,
        )

        # Complete SPEC-001 -> SPEC-002 becomes ready
        (self.specs_dir / "SPEC-001-base.md").write_text(
            "---\nid: SPEC-001\ntitle: \"Base\"\nstatus: completed\ndepends_on: []\n---\n"
        )
        self.assertEqual(
            sdd_helper.cmd_check_deps(type("Args", (), {"dir": str(self.specs_dir), "id": "SPEC-002"})()),
            0,
        )

        # list should succeed
        self.assertEqual(sdd_helper.cmd_list(type("Args", (), {"dir": str(self.specs_dir)})()), 0)

    def test_incremental_freeze_tests(self):
        spec_file = self.specs_dir / "SPEC-001-feature.md"
        spec_file.write_text("---\nid: SPEC-001\ntitle: \"Feature\"\nstatus: approved\n---\n")

        test_a = self.tests_dir / "test_task1.py"
        test_a.write_text("def test_one(): pass\n")

        checkpoint_path = Path(self.test_dir) / ".sdd_test_checkpoint.json"
        with patch.object(sdd_helper, "CHECKPOINT_FILE", str(checkpoint_path)):
            args_freeze = type("Args", (), {
                "dir": str(self.tests_dir),
                "specs_dir": str(self.specs_dir),
                "spec": "SPEC-001",
                "force": False,
                "commit": False,
            })()
            self.assertEqual(sdd_helper.cmd_freeze_tests(args_freeze), 0)

            # Task 2 adds a new test file without touching test_a -> incremental freeze succeeds
            test_b = self.tests_dir / "test_task2.py"
            test_b.write_text("def test_two(): pass\n")
            self.assertEqual(sdd_helper.cmd_freeze_tests(args_freeze), 0)

            # Modifying previously frozen test_a before next freeze -> blocked
            test_a.write_text("def test_one_tampered(): pass\n")
            self.assertEqual(sdd_helper.cmd_freeze_tests(args_freeze), 1)

    def test_invalid_state_transitions(self):
        spec1 = self.specs_dir / "SPEC-001-one.md"
        spec1.write_text("---\nid: SPEC-001\ntitle: \"One\"\nstatus: draft\n---\n")
        spec2 = self.specs_dir / "SPEC-002-two.md"
        spec2.write_text("---\nid: SPEC-002\ntitle: \"Two\"\nstatus: approved\n---\n")

        # Cannot close a draft spec
        self.assertEqual(
            sdd_helper.cmd_close(type("Args", (), {"dir": str(self.specs_dir), "id": "SPEC-001", "tests": None})()),
            1,
        )

        # Cannot freeze tests for a nonexistent spec
        checkpoint_path = Path(self.test_dir) / ".sdd_test_checkpoint.json"
        with patch.object(sdd_helper, "CHECKPOINT_FILE", str(checkpoint_path)):
            self.assertEqual(
                sdd_helper.cmd_freeze_tests(type("Args", (), {
                    "dir": str(self.tests_dir),
                    "specs_dir": str(self.specs_dir),
                    "spec": "SPEC-999",
                    "force": False,
                    "commit": False,
                })()),
                1,
            )

            # Freeze for SPEC-002, then try to close SPEC-001 or close SPEC-002 after marking completed
            (self.tests_dir / "test_two.py").write_text("def test_two(): pass\n")
            self.assertEqual(
                sdd_helper.cmd_freeze_tests(type("Args", (), {
                    "dir": str(self.tests_dir),
                    "specs_dir": str(self.specs_dir),
                    "spec": "SPEC-002",
                    "force": False,
                    "commit": False,
                })()),
                0,
            )
            # Approve SPEC-001 so status check passes, then verify checkpoint mismatch blocks close
            self.assertEqual(
                sdd_helper.cmd_approve(type("Args", (), {"dir": str(self.specs_dir), "id": "SPEC-001"})()),
                0,
            )
            self.assertEqual(
                sdd_helper.cmd_close(type("Args", (), {"dir": str(self.specs_dir), "id": "SPEC-001", "tests": None})()),
                1,
            )
            # Cannot re-approve an already approved spec
            self.assertEqual(
                sdd_helper.cmd_approve(type("Args", (), {"dir": str(self.specs_dir), "id": "SPEC-001"})()),
                1,
            )

    def test_coverage_ratchet_and_close_integration(self):
        baseline_path = Path(self.test_dir) / ".sdd_coverage_baseline.json"
        spec1 = self.specs_dir / "SPEC-001-one.md"
        spec1.write_text("---\nid: SPEC-001\ntitle: \"One\"\nstatus: approved\n---\n")
        spec2 = self.specs_dir / "SPEC-002-refactor.md"
        spec2.write_text(
            "---\nid: SPEC-002\ntitle: \"Refactor\"\nstatus: approved\nallow_coverage_drop: true\n---\n"
        )

        with patch.object(sdd_helper, "COVERAGE_BASELINE_FILE", str(baseline_path)), \
             patch.object(sdd_helper, "CHECKPOINT_FILE", str(Path(self.test_dir) / ".sdd_test_checkpoint.json")):
            # Invalid percentage -> fails
            self.assertEqual(
                sdd_helper.cmd_coverage_init(type("Args", (), {"pct": 105.0, "scope": "default"})()),
                1,
            )

            # Init default and frontend_logic scopes
            self.assertEqual(
                sdd_helper.cmd_coverage_init(type("Args", (), {"pct": 80.0, "scope": "default"})()),
                0,
            )
            self.assertEqual(
                sdd_helper.cmd_coverage_init(type("Args", (), {"pct": 90.0, "scope": "frontend_logic"})()),
                0,
            )

            # Maintained -> passes
            self.assertEqual(
                sdd_helper.cmd_coverage_check(type("Args", (), {"pct": 80.0, "scope": "default"})()),
                0,
            )

            # Raised -> passes and ratchets baseline up
            self.assertEqual(
                sdd_helper.cmd_coverage_check(type("Args", (), {"pct": 85.5, "scope": "default"})()),
                0,
            )
            data = json.loads(baseline_path.read_text(encoding="utf-8"))
            self.assertEqual(data["scopes"]["default"], 85.5)
            self.assertEqual(data["scopes"]["frontend_logic"], 90.0)

            # Dropped -> fails
            self.assertEqual(
                sdd_helper.cmd_coverage_check(type("Args", (), {"pct": 84.0, "scope": "default"})()),
                1,
            )

            # Close SPEC-001 without --coverage when baseline exists -> fails
            self.assertEqual(
                sdd_helper.cmd_close(type("Args", (), {"dir": str(self.specs_dir), "id": "SPEC-001", "tests": None})()),
                1,
            )

            # Close SPEC-001 with dropped --coverage -> fails, spec remains approved
            self.assertEqual(
                sdd_helper.cmd_close(type("Args", (), {
                    "dir": str(self.specs_dir),
                    "id": "SPEC-001",
                    "tests": None,
                    "coverage": 82.0,
                    "coverage_scope": "default",
                })()),
                1,
            )
            meta1, _ = sdd_helper.parse_frontmatter(spec1)
            self.assertEqual(meta1["status"], "approved")

            # Close SPEC-001 with raised --coverage -> succeeds and ratchets up
            self.assertEqual(
                sdd_helper.cmd_close(type("Args", (), {
                    "dir": str(self.specs_dir),
                    "id": "SPEC-001",
                    "tests": ["tests/test_one.py"],
                    "coverage": 88.0,
                    "coverage_scope": "default",
                })()),
                0,
            )
            meta1, _ = sdd_helper.parse_frontmatter(spec1)
            self.assertEqual(meta1["status"], "completed")
            data = json.loads(baseline_path.read_text(encoding="utf-8"))
            self.assertEqual(data["scopes"]["default"], 88.0)

            # Close SPEC-002 (has allow_coverage_drop: true) with lower coverage -> recalibrates and succeeds
            self.assertEqual(
                sdd_helper.cmd_close(type("Args", (), {
                    "dir": str(self.specs_dir),
                    "id": "SPEC-002",
                    "tests": None,
                    "coverage": 85.0,
                    "coverage_scope": "default",
                })()),
                0,
            )
            meta2, _ = sdd_helper.parse_frontmatter(spec2)
            self.assertEqual(meta2["status"], "completed")
            data = json.loads(baseline_path.read_text(encoding="utf-8"))
            self.assertEqual(data["scopes"]["default"], 85.0)

    def test_validate_spec_complete_and_test_traceability(self):
        spec_file = self.specs_dir / "SPEC-001-auth.md"
        spec_file.write_text("""---
id: SPEC-001
title: "User Auth"
status: draft
depends_on: []
supersedes: null
refs: []
created_at: 2026-12-14
completed_at: null
test_files: []
---

# SPEC-001: User Auth

## 1. Context & Motivation (Why)
Users need JWT-based login.

## 2. Requirements & Behavior (What)

### 2.1 Functional Requirements
- **REQ-1**: Authenticate valid credentials and respond fast (< 200ms) with a signed JWT.
- **REQ-2**: Reject invalid credentials with HTTP 401.

### 2.2 Data Models, Schemas & Contracts
POST /login accepts `{email, password}` and returns `{token}`.

### 2.3 Edge Cases & Error Handling
Empty password or unknown email returns HTTP 401 without leaking user existence.

## 3. Non-Goals & Boundaries (What NOT to do)
OAuth2 social login is out of scope.

## 4. Acceptance Criteria
- **AC-1** (covers REQ-1): Given a registered user, when POST /login with valid password, then return 200 and a valid JWT.
- **AC-2** (covers REQ-2): Given a registered user, when POST /login with wrong password, then return 401 Unauthorized.

## 5. Verification & Test Strategy
- **Test Levels**: Integration
- **Target Test Files**: `tests/test_auth.py`
- **Mocks / Fixtures Needed**: In-memory SQLite DB
- **Test Runner Command**: `pytest`
""", encoding="utf-8")

        # Valid spec passes strict validation
        args_val = type("Args", (), {
            "dir": str(self.specs_dir),
            "id": "SPEC-001",
            "check_tests": False,
            "tests_dir": str(self.tests_dir),
            "strict": True,
            "json": False,
        })()
        self.assertEqual(sdd_helper.cmd_validate(args_val), 0)

        # With --check-tests before tests exist -> fails
        args_val_tests = type("Args", (), {
            "dir": str(self.specs_dir),
            "id": "SPEC-001",
            "check_tests": True,
            "tests_dir": str(self.tests_dir),
            "strict": False,
            "json": False,
        })()
        self.assertEqual(sdd_helper.cmd_validate(args_val_tests), 1)

        # Add test covering only AC-1 -> still fails for AC-2
        test_file = self.tests_dir / "test_auth.py"
        test_file.write_text("# Covers: SPEC-001 AC-1\ndef test_login_ok(): pass\n", encoding="utf-8")
        self.assertEqual(sdd_helper.cmd_validate(args_val_tests), 1)

        # Cover AC-2 as well -> passes
        test_file.write_text(
            "# Covers: SPEC-001 AC-1\ndef test_login_ok(): pass\n\n"
            "# Covers: SPEC-001 AC-2\ndef test_login_fail(): pass\n",
            encoding="utf-8",
        )
        self.assertEqual(sdd_helper.cmd_validate(args_val_tests), 0)

    def test_validate_spec_catches_gaps_placeholders_and_vague_terms(self):
        # 1. Fresh scaffolded template should fail validation
        args_new = type("Args", (), {
            "dir": str(self.specs_dir),
            "title": "Unfilled Spec",
            "id": None,
        })()
        self.assertEqual(sdd_helper.cmd_new(args_new), 0)
        res_unfilled = sdd_helper.validate_spec(self.specs_dir / "SPEC-001-unfilled-spec.md")
        self.assertTrue(len(res_unfilled["errors"]) > 0)

        # 2. Spec with uncovered REQ-2, unknown REQ-99, missing REQ ref on AC-2, and vague term
        spec_bad = self.specs_dir / "SPEC-002-bad.md"
        spec_bad.write_text("""---
id: SPEC-002
title: "Bad Spec"
status: draft
---

# SPEC-002: Bad Spec

## 1. Context & Motivation (Why)
Motivation text.

## 2. Requirements & Behavior (What)

### 2.1 Functional Requirements
- **REQ-1**: Render the dashboard in a fast and intuitive way.
- **REQ-2**: Export CSV data.

### 2.3 Edge Cases & Error Handling
Handle empty dataset.

## 3. Non-Goals & Boundaries (What NOT to do)
No PDF export.

## 4. Acceptance Criteria
- **AC-1** (covers REQ-1, REQ-99): Given data, when opening dashboard, then it renders.
- **AC-2**: Given empty data, when opening dashboard, then show empty state.

## 5. Verification & Test Strategy
- **Test Runner Command**: `pytest`
""", encoding="utf-8")

        res_bad = sdd_helper.validate_spec(spec_bad)
        self.assertIn("REQ-2", res_bad["uncovered_requirements"])
        self.assertTrue(any("REQ-99" in e for e in res_bad["errors"]))
        self.assertTrue(any("AC-2 does not reference any REQ-X" in e for e in res_bad["errors"]))
        self.assertTrue(len(res_bad["vague_findings"]) >= 1)

        # 3. Spec with only vague warning passes non-strict, fails --strict
        spec_vague = self.specs_dir / "SPEC-003-vague.md"
        spec_vague.write_text("""---
id: SPEC-003
title: "Vague Spec"
status: draft
---

# SPEC-003: Vague Spec

## 1. Context & Motivation (Why)
Need search.

## 2. Requirements & Behavior (What)

### 2.1 Functional Requirements
- **REQ-1**: Search must be fast and robust.

### 2.3 Edge Cases & Error Handling
Empty query returns empty list.

## 3. Non-Goals & Boundaries (What NOT to do)
No fuzzy matching.

## 4. Acceptance Criteria
- **AC-1** (covers REQ-1): Given items, when searching, then matching items are returned.

## 5. Verification & Test Strategy
- **Test Runner Command**: `pytest`
""", encoding="utf-8")

        args_non_strict = type("Args", (), {
            "dir": str(self.specs_dir),
            "id": "SPEC-003",
            "check_tests": False,
            "tests_dir": str(self.tests_dir),
            "strict": False,
            "json": False,
        })()
        args_strict = type("Args", (), {
            "dir": str(self.specs_dir),
            "id": "SPEC-003",
            "check_tests": False,
            "tests_dir": str(self.tests_dir),
            "strict": True,
            "json": False,
        })()
        self.assertEqual(sdd_helper.cmd_validate(args_non_strict), 0)
        self.assertEqual(sdd_helper.cmd_validate(args_strict), 1)

    def test_circular_dependency_detection_and_reverse_deps(self):
        (self.specs_dir / "SPEC-001-a.md").write_text(
            "---\nid: SPEC-001\ntitle: \"A\"\nstatus: approved\ndepends_on:\n  - SPEC-002\n---\n"
        )
        (self.specs_dir / "SPEC-002-b.md").write_text(
            "---\nid: SPEC-002\ntitle: \"B\"\nstatus: approved\ndepends_on:\n  - SPEC-001\n---\n"
        )
        (self.specs_dir / "SPEC-003-c.md").write_text(
            "---\nid: SPEC-003\ntitle: \"C\"\nstatus: draft\ndepends_on:\n  - SPEC-002\n---\n"
        )

        specs = sdd_helper.get_all_specs(self.specs_dir)
        cycles = sdd_helper.find_dependency_cycles(specs)
        self.assertEqual(len(cycles), 1)
        self.assertEqual(set(cycles[0]), {"SPEC-001", "SPEC-002"})

        blocks = sdd_helper.build_reverse_dependency_map(specs)
        self.assertEqual(blocks["SPEC-002"], ["SPEC-001", "SPEC-003"])
        self.assertEqual(blocks["SPEC-001"], ["SPEC-002"])

        # check-deps fails on circular dependency
        self.assertEqual(
            sdd_helper.cmd_check_deps(type("Args", (), {"dir": str(self.specs_dir), "id": "SPEC-001"})()),
            1,
        )

        # new rejects self-dependency
        self.assertEqual(
            sdd_helper.cmd_new(type("Args", (), {
                "dir": str(self.specs_dir),
                "title": "Self Loop",
                "id": "SPEC-004",
                "depends_on": ["SPEC-004"],
            })()),
            1,
        )


if __name__ == "__main__":
    unittest.main()
