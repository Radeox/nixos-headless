#!/usr/bin/env python3
"""
sdd_helper.py - Helper script for Spec-Driven Development (SDD) in Antigravity.
Zero external dependencies (uses standard library only).
"""

import argparse
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path


DEFAULT_SPECS_DIR = "specs"
DEFAULT_TESTS_DIR = "tests"
CHECKPOINT_FILE = ".sdd_test_checkpoint.json"
COVERAGE_BASELINE_FILE = ".sdd_coverage_baseline.json"
IGNORED_TEST_DIRS = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".git", "node_modules"}
IGNORED_TEST_EXTENSIONS = {".pyc", ".pyo"}
TEMPLATE_PATH = Path(__file__).resolve().parent.parent / "resources" / "spec-template.md"

FALLBACK_TEMPLATE_BODY = """# {spec_id}: {title}

## 1. Context & Motivation (Why)

<!-- Explain the business problem, user pain point, or technical motivation behind this work. Why is it needed now? -->

## 2. Requirements & Behavior (What)

### 2.1 Functional Requirements

<!-- Numbered, unambiguous functional rules. Every requirement must map to at least one Acceptance Criterion (AC). -->
- **REQ-1**: ...
- **REQ-2**: ...

### 2.2 Data Models, Schemas & Contracts

<!-- Explicit inputs, outputs, types, payloads, database schema changes, CLI signatures, or API contracts. Write "N/A" if none. -->

### 2.3 Edge Cases & Error Handling

<!-- Explicit failure modes, boundary values, invalid inputs, timeouts, and expected error responses or rollback behavior. -->

## 3. Non-Goals & Boundaries (What NOT to do)

<!-- Explicit constraints, out-of-scope features, files/modules that MUST NOT be touched, and performance/architectural limits. -->

## 4. Acceptance Criteria

<!-- Discrete, measurable, and verifiable criteria (Given/When/Then). Every criterion must map to automated test(s) in tests/. Include at least one negative/edge-case criterion. -->
- **AC-1** (covers REQ-1): Given [precondition], when [action], then [expected outcome].
- **AC-2** (covers REQ-2): Given [invalid input / boundary / failure mode], when [action], then [expected error or rejection].

## 5. Verification & Test Strategy

<!-- Specify how the Acceptance Criteria will be verified so task decomposition is deterministic. -->
- **Test Levels**: <!-- e.g., Unit, Integration, E2E -->
- **Target Test Files**: <!-- e.g., tests/test_<feature>.py -->
- **Mocks / Fixtures Needed**: <!-- e.g., in-memory SQLite, mocked HTTP client, or "None (real dependencies)" -->
- **Test Runner Command**: <!-- e.g., pytest, npm test, ./vendor/bin/pest -->
"""


def _strip_yaml_inline_comment(val: str) -> str:
    """Strip an unquoted YAML inline comment (# ...) while preserving # inside quotes."""
    in_single = False
    in_double = False
    escaped = False
    for idx, ch in enumerate(val):
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_double:
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            if idx == 0 or val[idx - 1].isspace():
                return val[:idx].strip()
    return val.strip()


def parse_frontmatter(file_path: Path) -> tuple[dict, str]:
    """Extract YAML frontmatter and markdown body without external libraries."""
    content = file_path.read_text(encoding="utf-8")
    if not content.startswith("---"):
        return {}, content

    parts = content.split("---", 2)
    if len(parts) < 3:
        return {}, content

    raw_yaml = parts[1]
    body = parts[2]

    metadata = {}
    current_list_key = None

    for line in raw_yaml.splitlines():
        line_stripped = line.strip()
        if not line_stripped or line_stripped.startswith("#"):
            continue

        # Handle list item under current_list_key
        if line_stripped.startswith("- ") and current_list_key:
            item_val = line_stripped[2:].strip().strip("\"'")
            metadata[current_list_key].append(item_val)
            continue

        if ":" in line_stripped:
            current_list_key = None
            key, val = line_stripped.split(":", 1)
            key = key.strip()
            val = _strip_yaml_inline_comment(val.strip())

            if val == "[]" or val == "":
                metadata[key] = []
                current_list_key = key
            elif val.startswith("[") and val.endswith("]"):
                items = [x.strip().strip("\"'") for x in val[1:-1].split(",") if x.strip()]
                metadata[key] = items
            elif val.lower() == "null" or val.lower() == "none":
                metadata[key] = None
            elif val.lower() == "true":
                metadata[key] = True
            elif val.lower() == "false":
                metadata[key] = False
            else:
                metadata[key] = val.strip("\"'")

    return metadata, body


def serialize_frontmatter(metadata: dict) -> str:
    """Format metadata dictionary back into clean YAML frontmatter."""
    lines = ["---"]
    for key, val in metadata.items():
        if val is None:
            lines.append(f"{key}: null")
        elif isinstance(val, bool):
            lines.append(f"{key}: {str(val).lower()}")
        elif isinstance(val, list):
            if not val:
                lines.append(f"{key}: []")
            else:
                lines.append(f"{key}:")
                for item in val:
                    lines.append(f"  - {item}")
        else:
            lines.append(f"{key}: {val}")
    lines.append("---")
    return "\n".join(lines)


def slugify(text: str) -> str:
    """Convert title string into a url/file-friendly slug."""
    text = text.lower()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_-]+", "-", text)
    return text.strip("-")


def get_all_specs(specs_dir: Path) -> list[tuple[Path, dict]]:
    """Scan specs directory and return list of (file_path, metadata) tuples."""
    if not specs_dir.exists():
        return []

    specs = []
    for file_path in sorted(specs_dir.glob("*.md")):
        metadata, _ = parse_frontmatter(file_path)
        spec_id = metadata.get("id")
        if not spec_id:
            match = re.match(r"(SPEC-\d+)", file_path.name, re.IGNORECASE)
            spec_id = match.group(1).upper() if match else file_path.stem
            metadata["id"] = spec_id
        if "status" not in metadata:
            metadata["status"] = "draft"
        if "title" not in metadata:
            metadata["title"] = file_path.stem
        if "depends_on" not in metadata or metadata["depends_on"] is None:
            metadata["depends_on"] = []
        if "supersedes" not in metadata or metadata["supersedes"] == []:
            metadata["supersedes"] = None
        if "refs" not in metadata or metadata["refs"] is None:
            metadata["refs"] = []
        specs.append((file_path, metadata))
    return specs


def find_spec_by_id(specs_dir: Path, target_id: str) -> tuple[Path | None, dict | None]:
    """Find a spec file and metadata by its Spec ID."""
    target_upper = target_id.upper()
    for file_path, meta in get_all_specs(specs_dir):
        if str(meta.get("id", "")).upper() == target_upper:
            return file_path, meta
    return None, None


def compute_next_id(specs: list[tuple[Path, dict]]) -> str:
    """Compute the next sequential SPEC-XXX ID."""
    max_num = 0
    for _, meta in specs:
        spec_id = str(meta.get("id", ""))
        match = re.search(r"SPEC-(\d+)", spec_id, re.IGNORECASE)
        if match:
            num = int(match.group(1))
            if num > max_num:
                max_num = num
    return f"SPEC-{max_num + 1:03d}"


def get_unmet_dependencies(meta: dict, status_map: dict[str, str]) -> list[str]:
    """Return list of dependency IDs that are not yet 'completed'."""
    deps = meta.get("depends_on") or []
    unmet = []
    for dep in deps:
        dep_upper = str(dep).upper()
        if status_map.get(dep_upper) != "completed":
            unmet.append(dep_upper)
    return unmet


def load_template_body(spec_id: str, title: str) -> str:
    """Load the markdown body from resources/spec-template.md and substitute heading placeholders."""
    if TEMPLATE_PATH.exists():
        _, body = parse_frontmatter(TEMPLATE_PATH)
        body_clean = body.lstrip("\n")
        body_clean = re.sub(
            r"^#\s+SPEC-XXX:\s+.*$",
            f"# {spec_id}: {title}",
            body_clean,
            count=1,
            flags=re.MULTILINE,
        )
        return body_clean
    return FALLBACK_TEMPLATE_BODY.format(spec_id=spec_id, title=title)


def cmd_list(args):
    """List all specifications grouped by status."""
    specs_dir = Path(args.dir)
    specs = get_all_specs(specs_dir)
    next_id = compute_next_id(specs)

    if not specs:
        print(f"No specifications found in '{specs_dir}'.")
        print(f"Next available ID: {next_id}")
        return 0

    status_map = {
        str(meta.get("id", "")).upper(): str(meta.get("status", "draft")).lower()
        for _, meta in specs
    }

    superseded_by_map = {}
    for _, meta in specs:
        sup = meta.get("supersedes")
        if sup:
            superseded_by_map[str(sup).upper()] = str(meta.get("id", "")).upper()

    by_status = {
        "approved": [],
        "draft": [],
        "completed": [],
        "superseded": [],
        "rejected": [],
        "other": []
    }

    for file_path, meta in specs:
        status = str(meta.get("status", "draft")).lower()
        if status in by_status:
            by_status[status].append((file_path, meta))
        else:
            by_status["other"].append((file_path, meta))

    print(f"\n==================== SDD SPECIFICATIONS ({specs_dir}) ====================")

    # 1. Approved (Ready for implementation)
    print(f"\n[ APPROVED - Ready to Implement ] ({len(by_status['approved'])})")
    if by_status["approved"]:
        for path, meta in by_status["approved"]:
            unmet = get_unmet_dependencies(meta, status_map)
            dep_badge = f" [BLOCKED by: {', '.join(unmet)}]" if unmet else " [READY]"
            print(f"  * {meta.get('id', 'N/A')}: {meta.get('title', 'Untitled')}{dep_badge} -> {path}")
    else:
        print("  (None)")

    # 2. Drafts (Awaiting review or elaboration)
    print(f"\n[ DRAFT - In Definition / Review ] ({len(by_status['draft'])})")
    if by_status["draft"]:
        for path, meta in by_status["draft"]:
            deps = meta.get("depends_on") or []
            dep_info = f" (depends_on: {', '.join(deps)})" if deps else ""
            print(f"  * {meta.get('id', 'N/A')}: {meta.get('title', 'Untitled')}{dep_info} -> {path}")
    else:
        print("  (None)")

    # 3. Completed
    print(f"\n[ COMPLETED ] ({len(by_status['completed'])})")
    if by_status["completed"]:
        for path, meta in by_status["completed"]:
            spec_id = str(meta.get("id", "N/A")).upper()
            date_done = meta.get("completed_at") or meta.get("created_at") or ""
            sup_badge = f" [SUPERSEDED by {superseded_by_map[spec_id]}]" if spec_id in superseded_by_map else ""
            print(f"  * {spec_id}: {meta.get('title', 'Untitled')} ({date_done}){sup_badge}")
    else:
        print("  (None)")

    # 4. Superseded / Rejected
    if by_status["superseded"]:
        print(f"\n[ SUPERSEDED ] ({len(by_status['superseded'])})")
        for path, meta in by_status["superseded"]:
            print(f"  * {meta.get('id', 'N/A')}: {meta.get('title', 'Untitled')}")

    if by_status["rejected"]:
        print(f"\n[ REJECTED ] ({len(by_status['rejected'])})")
        for path, meta in by_status["rejected"]:
            print(f"  * {meta.get('id', 'N/A')}: {meta.get('title', 'Untitled')}")

    print("----------------------------------------------------------------------")
    print(f"Next recommended Spec ID: {next_id}\n")
    return 0


def cmd_next_id(args):
    """Output only the next available Spec ID."""
    specs_dir = Path(args.dir)
    specs = get_all_specs(specs_dir)
    print(compute_next_id(specs))
    return 0


def cmd_new(args):
    """Scaffold a new spec file from resources/spec-template.md."""
    if getattr(args, "verify_clean", False):
        if cmd_verify_clean(args) != 0:
            return 1

    specs_dir = Path(args.dir)
    specs_dir.mkdir(parents=True, exist_ok=True)

    specs = get_all_specs(specs_dir)
    spec_id = args.id.upper() if args.id else compute_next_id(specs)
    title = args.title.strip()
    slug = slugify(title)
    filename = f"{spec_id}-{slug}.md" if slug else f"{spec_id}.md"
    target_path = specs_dir / filename

    if target_path.exists():
        print(f"Error: Spec file already exists at '{target_path}'", file=sys.stderr)
        return 1

    today = datetime.date.today().isoformat()
    depends_on = [d.upper() for d in (getattr(args, "depends_on", None) or [])]
    supersedes_arg = getattr(args, "supersedes", None)
    supersedes = supersedes_arg.upper() if supersedes_arg else None
    refs = list(getattr(args, "refs", None) or [])

    frontmatter = serialize_frontmatter({
        "id": spec_id,
        "title": f'"{title}"',
        "status": "draft",
        "depends_on": depends_on,
        "supersedes": supersedes,
        "refs": refs,
        "created_at": today,
        "completed_at": None,
        "test_files": [],
    })

    body = load_template_body(spec_id, title)
    template_content = f"{frontmatter}\n\n{body}"
    target_path.write_text(template_content, encoding="utf-8")
    print(f"Created new spec: {target_path}")
    print(f"ID: {spec_id}")
    return 0


def cmd_approve(args):
    """Mark a draft specification as approved (locking it for implementation)."""
    specs_dir = Path(args.dir)
    target_id = args.id.upper()
    target_file, meta = find_spec_by_id(specs_dir, target_id)

    if not target_file or meta is None:
        print(f"ERROR: Specification '{target_id}' not found in '{specs_dir}'.", file=sys.stderr)
        return 1

    meta, body = parse_frontmatter(target_file)
    current_status = str(meta.get("status", "draft")).lower()
    if current_status != "draft":
        print(
            f"ERROR: Specification '{target_id}' has status '{current_status}'. Only 'draft' specifications can be approved.",
            file=sys.stderr,
        )
        return 1

    meta["status"] = "approved"
    if isinstance(meta.get("title"), str) and not (meta["title"].startswith('"') and meta["title"].endswith('"')):
        meta["title"] = f'"{meta["title"]}"'

    new_content = serialize_frontmatter(meta) + "\n" + body
    target_file.write_text(new_content, encoding="utf-8")
    print(f"Specification {target_id} marked as APPROVED in '{target_file}'.")
    print("RULE: Spec body is now FROZEN. No modifications are permitted during implementation.")
    return 0


def cmd_check_deps(args):
    """Verify that a spec is approved and all its depends_on specs are completed."""
    specs_dir = Path(args.dir)
    target_id = args.id.upper()
    specs = get_all_specs(specs_dir)

    status_map = {
        str(meta.get("id", "")).upper(): str(meta.get("status", "draft")).lower()
        for _, meta in specs
    }

    target_meta = None
    for _, meta in specs:
        if str(meta.get("id", "")).upper() == target_id:
            target_meta = meta
            break

    if not target_meta:
        print(f"ERROR: Specification '{target_id}' not found in '{specs_dir}'.", file=sys.stderr)
        return 1

    status = str(target_meta.get("status", "draft")).lower()
    if status != "approved":
        print(f"ERROR: Specification '{target_id}' has status '{status}' (must be 'approved' before implementation).", file=sys.stderr)
        return 1

    unmet = get_unmet_dependencies(target_meta, status_map)
    if unmet:
        print(f"ERROR: Specification '{target_id}' has unmet dependencies that are not yet 'completed': {', '.join(unmet)}", file=sys.stderr)
        return 1

    print(f"OK: Specification '{target_id}' is approved and all dependencies are satisfied.")
    return 0


def cmd_verify_clean(args=None):
    """Ensure git working tree is clean before starting an SDD task or creating a new spec."""
    cwd = None
    if args and getattr(args, "dir", None):
        target = Path(args.dir)
        cwd = str(target if target.is_dir() else target.parent)
    try:
        res = subprocess.run(
            ["git", "status", "--porcelain"],
            capture_output=True,
            text=True,
            check=True,
            cwd=cwd
        )
    except FileNotFoundError:
        print("Warning: git is not installed or not in PATH.", file=sys.stderr)
        return 0
    except subprocess.CalledProcessError as e:
        print(f"Warning: Not a git repository or git error: {e}", file=sys.stderr)
        return 0

    lines = [
        line for line in res.stdout.splitlines()
        if line.strip() and not line.strip().endswith(CHECKPOINT_FILE)
    ]
    if lines:
        print("ERROR: Git working directory is not clean! Uncommitted changes found:\n", file=sys.stderr)
        print("\n".join(lines), file=sys.stderr)
        print("\nPlease commit, stash, or revert changes before writing a new spec or starting an SDD implementation.", file=sys.stderr)
        return 1

    print("OK: Git working directory is clean.")
    return 0


def hash_file(path: Path) -> str:
    """Compute sha256 checksum of a file."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def snapshot_tests(tests_dir: Path) -> dict[str, str]:
    """Return dictionary of relative_path -> sha256 for all test files in tests/, ignoring cache artifacts."""
    snapshot = {}
    if not tests_dir.exists():
        return snapshot
    for root, dirs, files in os.walk(tests_dir):
        dirs[:] = [d for d in dirs if d not in IGNORED_TEST_DIRS]
        for f in files:
            if Path(f).suffix in IGNORED_TEST_EXTENSIONS:
                continue
            full_path = Path(root) / f
            rel_path = str(full_path.relative_to(tests_dir))
            snapshot[rel_path] = hash_file(full_path)
    return snapshot


def verify_spec_immutability(checkpoint_data: dict) -> list[str]:
    """Verify that the locked specification file has not been modified or deleted."""
    spec_file = checkpoint_data.get("spec_file")
    expected_hash = checkpoint_data.get("spec_hash")
    if not spec_file or not expected_hash:
        return []

    spec_path = Path(spec_file)
    if not spec_path.exists():
        return [f"DELETED locked specification file: {spec_path}"]
    current_hash = hash_file(spec_path)
    if current_hash != expected_hash:
        return [f"MODIFIED locked specification file: {spec_path}"]
    return []


def cmd_freeze_tests(args):
    """Record current snapshot of test files (and optionally spec file) to lock them before coding.
    If a checkpoint already exists (e.g. from a previous task in the same spec),
    verify that previously frozen test files and the locked spec file were not modified or deleted
    unless --force is passed.
    """
    tests_dir = Path(args.dir)
    specs_dir = Path(getattr(args, "specs_dir", DEFAULT_SPECS_DIR) or DEFAULT_SPECS_DIR)
    checkpoint_path = Path(CHECKPOINT_FILE)
    current_snapshot = snapshot_tests(tests_dir)

    existing_data = {}
    if checkpoint_path.exists():
        with open(checkpoint_path, "r", encoding="utf-8") as f:
            existing_data = json.load(f)

    if existing_data and not getattr(args, "force", False):
        frozen_files = existing_data.get("files", {})
        violations = []
        for rel_path, old_hash in frozen_files.items():
            if rel_path not in current_snapshot:
                violations.append(f"DELETED previously frozen test: {tests_dir / rel_path}")
            elif current_snapshot[rel_path] != old_hash:
                violations.append(f"MODIFIED previously frozen test: {tests_dir / rel_path}")

        violations.extend(verify_spec_immutability(existing_data))

        if violations:
            print("\n" + "!" * 70, file=sys.stderr)
            print("STRICT SDD VIOLATION DURING INCREMENTAL FREEZE!", file=sys.stderr)
            print("Previously frozen test or spec files were altered:", file=sys.stderr)
            print("!" * 70, file=sys.stderr)
            for v in violations:
                print(f"  * {v}", file=sys.stderr)
            print("\nAction required: Revert changes to previously frozen files, or add new tests in a separate file.", file=sys.stderr)
            return 1

    spec_id = getattr(args, "spec", None) or existing_data.get("spec_id")
    spec_file = existing_data.get("spec_file")
    spec_hash = existing_data.get("spec_hash")

    if getattr(args, "spec", None):
        found_path, _ = find_spec_by_id(specs_dir, args.spec)
        if not found_path or not found_path.exists():
            print(f"ERROR: Specification '{args.spec.upper()}' not found in '{specs_dir}'.", file=sys.stderr)
            return 1
        spec_id = args.spec.upper()
        spec_file = str(found_path)
        spec_hash = hash_file(found_path)

    checkpoint_payload = {
        "timestamp": datetime.datetime.now().isoformat(),
        "tests_dir": str(tests_dir),
        "files": current_snapshot,
    }
    if spec_id:
        checkpoint_payload["spec_id"] = spec_id
    if spec_file and spec_hash:
        checkpoint_payload["spec_file"] = spec_file
        checkpoint_payload["spec_hash"] = spec_hash

    with open(checkpoint_path, "w", encoding="utf-8") as f:
        json.dump(checkpoint_payload, f, indent=2)

    print(f"Successfully frozen {len(current_snapshot)} test file(s) in '{tests_dir}'.")
    if spec_file:
        print(f"Locked specification checksum for '{spec_file}'.")
    print(f"Checkpoint saved to '{checkpoint_path}'.")
    print("RULE: Test and Spec files are now LOCKED. No modifications are allowed during coding phase.")

    if getattr(args, "commit", False):
        msg = getattr(args, "message", None)
        if not msg:
            if spec_id:
                msg = f"test({spec_id.upper()}): add failing tests and freeze checkpoint"
            else:
                msg = "test: add failing tests and freeze checkpoint"
        try:
            subprocess.run(["git", "add", str(tests_dir)], check=True)
            res = subprocess.run(
                ["git", "commit", "-m", msg, "--", str(tests_dir)],
                capture_output=True,
                text=True,
            )
            if res.returncode == 0:
                print(f"Committed frozen tests to git: '{msg}'")
            else:
                print(f"Git commit output: {res.stdout.strip()} {res.stderr.strip()}")
        except Exception as e:
            print(f"Warning: Failed to commit tests to git: {e}", file=sys.stderr)

    return 0


def cmd_check_tests(args):
    """Verify that test files and locked spec file have not been modified since freeze-tests."""
    checkpoint_path = Path(CHECKPOINT_FILE)
    if not checkpoint_path.exists():
        print(f"Notice: No active test checkpoint found ('{checkpoint_path}'). Nothing to verify.")
        return 0

    with open(checkpoint_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    tests_dir = Path(data.get("tests_dir", args.dir))
    frozen_files = data.get("files", {})
    current_files = snapshot_tests(tests_dir)

    violations = []

    # Check for modified or deleted test files
    for rel_path, old_hash in frozen_files.items():
        if rel_path not in current_files:
            violations.append(f"DELETED: {tests_dir / rel_path}")
        elif current_files[rel_path] != old_hash:
            violations.append(f"MODIFIED: {tests_dir / rel_path}")

    # Check for newly added test files during coding
    for rel_path in current_files:
        if rel_path not in frozen_files:
            violations.append(f"ADDED: {tests_dir / rel_path}")

    # Check locked spec file immutability
    violations.extend(verify_spec_immutability(data))

    if violations:
        print("\n" + "!" * 70, file=sys.stderr)
        print("STRICT SDD VIOLATION: Test or Spec immutability broken!", file=sys.stderr)
        print("Frozen files were modified during the code implementation phase.", file=sys.stderr)
        print("!" * 70, file=sys.stderr)
        for v in violations:
            print(f"  * {v}", file=sys.stderr)
        print("\nAction required: Revert any changes made to tests/ or specs/ and fix the production code instead.", file=sys.stderr)
        print("If tests or specs are genuinely incorrect, STOP and escalate to the user immediately.\n", file=sys.stderr)
        return 1

    print(f"OK: All {len(frozen_files)} frozen test files (and locked spec) are intact and unmodified.")
    return 0


def _validate_pct(pct: float) -> float:
    """Validate that a coverage percentage is between 0 and 100."""
    val = float(pct)
    if val < 0.0 or val > 100.0:
        raise ValueError(f"Coverage percentage must be between 0 and 100 (got {val}).")
    return round(val, 2)


def _load_coverage_baseline(baseline_path: Path) -> dict:
    """Load coverage baseline JSON file."""
    with open(baseline_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if "scopes" not in data or not isinstance(data["scopes"], dict):
        data["scopes"] = {}
    return data


def _save_coverage_baseline(baseline_path: Path, data: dict) -> None:
    """Save coverage baseline JSON file."""
    with open(baseline_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.write("\n")


def cmd_coverage_init(args):
    """Initialize or set a coverage baseline percentage for a given scope."""
    try:
        pct = _validate_pct(args.pct)
    except ValueError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1

    scope = getattr(args, "scope", None) or "default"
    baseline_path = Path(COVERAGE_BASELINE_FILE)

    if baseline_path.exists():
        data = _load_coverage_baseline(baseline_path)
    else:
        data = {"scopes": {}}

    data["scopes"][scope] = pct
    data["updated_at"] = datetime.date.today().isoformat()
    _save_coverage_baseline(baseline_path, data)
    print(f"Coverage baseline for scope '{scope}' set to {pct:.2f}% in '{baseline_path}'.")
    return 0


def _apply_coverage_ratchet(
    pct_raw: float,
    scope: str = "default",
    spec_id: str | None = None,
    allow_drop: bool = False,
) -> int:
    """Check current coverage against baseline and ratchet up if improved."""
    try:
        pct = _validate_pct(pct_raw)
    except ValueError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1

    baseline_path = Path(COVERAGE_BASELINE_FILE)
    if not baseline_path.exists():
        print(f"Notice: No coverage baseline found ('{baseline_path}'). Skipping coverage check.")
        return 0

    data = _load_coverage_baseline(baseline_path)
    scopes = data.get("scopes", {})
    if scope not in scopes:
        print(
            f"ERROR: Coverage scope '{scope}' not found in '{baseline_path}'. "
            f"Run 'coverage-init --pct {pct} --scope {scope}' first.",
            file=sys.stderr,
        )
        return 1

    baseline = float(scopes[scope])
    if pct < baseline:
        if allow_drop:
            data["scopes"][scope] = pct
            data["updated_at"] = datetime.date.today().isoformat()
            if spec_id:
                data["last_spec"] = spec_id.upper()
            _save_coverage_baseline(baseline_path, data)
            print(
                f"WARNING: Coverage for scope '{scope}' recalibrated from {baseline:.2f}% to {pct:.2f}% "
                f"(allowed drop)."
            )
            return 0

        print("\n" + "!" * 70, file=sys.stderr)
        print("STRICT SDD VIOLATION: Coverage Ratchet failed!", file=sys.stderr)
        print("!" * 70, file=sys.stderr)
        print(f"  * Scope '{scope}': current {pct:.2f}% < baseline {baseline:.2f}%", file=sys.stderr)
        print(
            "\nAction required: Add tests for uncovered logic (or use --allow-drop / allow_coverage_drop: true "
            "if explicitly authorized for refactoring).",
            file=sys.stderr,
        )
        return 1

    if pct > baseline:
        data["scopes"][scope] = pct
        data["updated_at"] = datetime.date.today().isoformat()
        if spec_id:
            data["last_spec"] = spec_id.upper()
        _save_coverage_baseline(baseline_path, data)
        print(f"OK: Coverage for scope '{scope}' raised from {baseline:.2f}% to {pct:.2f}% (new baseline saved).")
    else:
        print(f"OK: Coverage for scope '{scope}' maintained at {pct:.2f}% (baseline {baseline:.2f}%).")
    return 0


def cmd_coverage_check(args):
    """Verify current coverage against baseline and ratchet up if improved."""
    allow_drop = bool(getattr(args, "allow_drop", False))
    spec_id = getattr(args, "spec", None)
    if spec_id and not allow_drop:
        specs_dir = Path(getattr(args, "specs_dir", DEFAULT_SPECS_DIR) or DEFAULT_SPECS_DIR)
        spec_path, _ = find_spec_by_id(specs_dir, spec_id)
        if spec_path:
            spec_meta, _ = parse_frontmatter(spec_path)
            allow_drop = bool(spec_meta.get("allow_coverage_drop", False))

    return _apply_coverage_ratchet(
        pct_raw=args.pct,
        scope=getattr(args, "scope", None) or "default",
        spec_id=spec_id,
        allow_drop=allow_drop,
    )


def cmd_close(args):
    """Mark a specification as completed and record its test files after verifying immutability."""
    specs_dir = Path(args.dir)
    target_id = args.id.upper()
    target_file, _ = find_spec_by_id(specs_dir, target_id)

    if not target_file:
        print(f"Error: Specification '{target_id}' not found in '{specs_dir}'.", file=sys.stderr)
        return 1

    meta, body = parse_frontmatter(target_file)
    current_status = str(meta.get("status", "draft")).lower()
    if current_status != "approved":
        print(
            f"ERROR: Specification '{target_id}' has status '{current_status}'. Only 'approved' specifications can be closed.",
            file=sys.stderr,
        )
        return 1

    # Verify checkpoint immutability before closing if checkpoint exists
    checkpoint_path = Path(CHECKPOINT_FILE)
    if checkpoint_path.exists():
        with open(checkpoint_path, "r", encoding="utf-8") as f:
            checkpoint_data = json.load(f)
        locked_spec_id = checkpoint_data.get("spec_id")
        if locked_spec_id and str(locked_spec_id).upper() != target_id:
            print(
                f"ERROR: Active checkpoint is locked to '{str(locked_spec_id).upper()}', cannot close '{target_id}'.",
                file=sys.stderr,
            )
            return 1
        spec_violations = verify_spec_immutability(checkpoint_data)
        if spec_violations:
            print("\n" + "!" * 70, file=sys.stderr)
            print("STRICT SDD VIOLATION: Specification was modified during implementation!", file=sys.stderr)
            print("!" * 70, file=sys.stderr)
            for v in spec_violations:
                print(f"  * {v}", file=sys.stderr)
            print("\nAction required: Revert unauthorized changes to the specification before closing.", file=sys.stderr)
            return 1

    # Enforce coverage ratchet if baseline file exists
    baseline_path = Path(COVERAGE_BASELINE_FILE)
    if baseline_path.exists():
        coverage_pct = getattr(args, "coverage", None)
        if coverage_pct is None:
            print(
                f"ERROR: '{COVERAGE_BASELINE_FILE}' exists, so '--coverage <pct>' is required when closing '{target_id}'.",
                file=sys.stderr,
            )
            return 1
        allow_drop = bool(getattr(args, "allow_coverage_drop", False)) or bool(meta.get("allow_coverage_drop", False))
        coverage_scope = getattr(args, "coverage_scope", None) or "default"
        if _apply_coverage_ratchet(
            pct_raw=coverage_pct,
            scope=coverage_scope,
            spec_id=target_id,
            allow_drop=allow_drop,
        ) != 0:
            return 1

    meta["status"] = "completed"
    meta["completed_at"] = datetime.date.today().isoformat()
    if isinstance(meta.get("title"), str) and not (meta["title"].startswith('"') and meta["title"].endswith('"')):
        meta["title"] = f'"{meta["title"]}"'
    if args.tests:
        current_tests = set(meta.get("test_files") or [])
        current_tests.update(args.tests)
        meta["test_files"] = sorted(list(current_tests))

    new_content = serialize_frontmatter(meta) + "\n" + body
    target_file.write_text(new_content, encoding="utf-8")

    # Clean up checkpoint file if present
    if checkpoint_path.exists():
        checkpoint_path.unlink()

    print(f"Specification {target_id} marked as COMPLETED in '{target_file}'.")
    return 0


def main():
    parser = argparse.ArgumentParser(description="SDD Helper Tool for Antigravity")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # list
    p_list = subparsers.add_parser("list", help="List all specs grouped by status")
    p_list.add_argument("--dir", default=DEFAULT_SPECS_DIR, help="Path to specs directory")
    p_list.set_defaults(func=cmd_list)

    # next-id
    p_next = subparsers.add_parser("next-id", help="Get next available Spec ID")
    p_next.add_argument("--dir", default=DEFAULT_SPECS_DIR, help="Path to specs directory")
    p_next.set_defaults(func=cmd_next_id)

    # new
    p_new = subparsers.add_parser("new", help="Scaffold a new spec")
    p_new.add_argument("--title", required=True, help="Title of the specification")
    p_new.add_argument("--id", default=None, help="Custom Spec ID (e.g. SPEC-001)")
    p_new.add_argument("--depends-on", nargs="*", default=[], help="List of Spec IDs this spec depends on")
    p_new.add_argument("--supersedes", default=None, help="Spec ID that this specification supersedes (e.g. SPEC-001)")
    p_new.add_argument("--refs", nargs="*", default=[], help="List of reference docs/data-models paths")
    p_new.add_argument("--dir", default=DEFAULT_SPECS_DIR, help="Path to specs directory")
    p_new.add_argument("--verify-clean", action="store_true", help="Ensure git working tree is clean before scaffolding")
    p_new.set_defaults(func=cmd_new)

    # approve
    p_approve = subparsers.add_parser("approve", help="Mark a draft spec as approved (freezing its body)")
    p_approve.add_argument("--id", required=True, help="Spec ID to approve (e.g. SPEC-001)")
    p_approve.add_argument("--dir", default=DEFAULT_SPECS_DIR, help="Path to specs directory")
    p_approve.set_defaults(func=cmd_approve)

    # check-deps
    p_deps = subparsers.add_parser("check-deps", help="Verify spec is approved and all depends_on are completed")
    p_deps.add_argument("--id", required=True, help="Spec ID to check (e.g. SPEC-002)")
    p_deps.add_argument("--dir", default=DEFAULT_SPECS_DIR, help="Path to specs directory")
    p_deps.set_defaults(func=cmd_check_deps)

    # verify-clean
    p_clean = subparsers.add_parser("verify-clean", help="Check git working tree is clean")
    p_clean.add_argument("--dir", default=None, help="Working directory / repository path to check")
    p_clean.set_defaults(func=cmd_verify_clean)

    # freeze-tests
    p_freeze = subparsers.add_parser("freeze-tests", help="Lock test files (and spec checksum) before coding")
    p_freeze.add_argument("--dir", default=DEFAULT_TESTS_DIR, help="Path to tests directory")
    p_freeze.add_argument("--specs-dir", default=DEFAULT_SPECS_DIR, help="Path to specs directory")
    p_freeze.add_argument("--force", action="store_true", help="Force overwrite checkpoint (requires user approval)")
    p_freeze.add_argument("--commit", action="store_true", help="Commit frozen tests to git")
    p_freeze.add_argument("--spec", default=None, help="Spec ID to lock and use for commit message (e.g. SPEC-001)")
    p_freeze.add_argument("--message", default=None, help="Custom commit message for frozen tests")
    p_freeze.set_defaults(func=cmd_freeze_tests)

    # check-tests
    p_check = subparsers.add_parser("check-tests", help="Verify tests and locked spec remain untouched")
    p_check.add_argument("--dir", default=DEFAULT_TESTS_DIR, help="Path to tests directory")
    p_check.set_defaults(func=cmd_check_tests)

    # coverage-init
    p_cov_init = subparsers.add_parser("coverage-init", help="Initialize or set coverage baseline percentage")
    p_cov_init.add_argument("--pct", type=float, required=True, help="Baseline coverage percentage (0-100)")
    p_cov_init.add_argument("--scope", default="default", help="Coverage scope name (e.g. default, backend, frontend_logic)")
    p_cov_init.set_defaults(func=cmd_coverage_init)

    # coverage-check
    p_cov_check = subparsers.add_parser("coverage-check", help="Check coverage against baseline and ratchet up")
    p_cov_check.add_argument("--pct", type=float, required=True, help="Current coverage percentage (0-100)")
    p_cov_check.add_argument("--scope", default="default", help="Coverage scope name")
    p_cov_check.add_argument("--spec", default=None, help="Optional Spec ID (checks allow_coverage_drop in frontmatter)")
    p_cov_check.add_argument("--specs-dir", default=DEFAULT_SPECS_DIR, help="Path to specs directory")
    p_cov_check.add_argument("--allow-drop", action="store_true", help="Allow baseline recalibration downward (refactoring)")
    p_cov_check.set_defaults(func=cmd_coverage_check)

    # close
    p_close = subparsers.add_parser("close", help="Mark spec completed")
    p_close.add_argument("--id", required=True, help="Spec ID to close (e.g. SPEC-001)")
    p_close.add_argument("--tests", nargs="*", help="List of test files implemented")
    p_close.add_argument("--coverage", type=float, default=None, help="Current coverage percentage (required if .sdd_coverage_baseline.json exists)")
    p_close.add_argument("--coverage-scope", default="default", help="Coverage scope name to check/ratchet")
    p_close.add_argument("--allow-coverage-drop", action="store_true", help="Allow baseline recalibration downward")
    p_close.add_argument("--dir", default=DEFAULT_SPECS_DIR, help="Path to specs directory")
    p_close.set_defaults(func=cmd_close)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
