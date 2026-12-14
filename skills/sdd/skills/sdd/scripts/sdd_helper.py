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

VAGUE_TERMS = (
    "fast",
    "quick",
    "quickly",
    "robust",
    "user-friendly",
    "intuitive",
    "seamlessly",
    "efficiently",
    "appropriately",
    "easily",
    "smooth",
    "smoothly",
    "cleanly",
    "properly",
    "reasonable",
    "reasonably",
    "scalable",
    "high performance",
    "etc.",
)

MEASURABLE_THRESHOLD_RE = re.compile(
    r"(\b\d+(\.\d+)?\s*(ms|s|sec|secs|seconds|min|mins|minutes|%|mb|kb|gb|tb|bytes|b|req/s|rps|px|items|retries|attempts|chars|characters|lines|rows)\b)"
    r"|([<>]=?\s*\d+)",
    re.IGNORECASE,
)

PLACEHOLDER_PATTERNS = (
    re.compile(r"^\s*-\s*\*\*REQ-\d+\*\*:\s*\.\.\.\s*$"),
    re.compile(r"\[precondition\]", re.IGNORECASE),
    re.compile(r"\[action\]", re.IGNORECASE),
    re.compile(r"\[expected outcome\]", re.IGNORECASE),
    re.compile(r"\[invalid input", re.IGNORECASE),
    re.compile(r"\[expected error", re.IGNORECASE),
)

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


def build_reverse_dependency_map(specs: list[tuple[Path, dict]]) -> dict[str, list[str]]:
    """Map each Spec ID to the sorted list of Spec IDs that depend on it."""
    blocks: dict[str, set[str]] = {}
    for _, meta in specs:
        spec_id = str(meta.get("id", "")).upper()
        for dep in (meta.get("depends_on") or []):
            dep_upper = str(dep).upper()
            blocks.setdefault(dep_upper, set()).add(spec_id)
    return {k: sorted(v) for k, v in blocks.items()}


def find_dependency_cycles(specs: list[tuple[Path, dict]]) -> list[list[str]]:
    """Detect circular dependencies in the depends_on graph. Returns list of cycle paths."""
    graph: dict[str, list[str]] = {}
    for _, meta in specs:
        spec_id = str(meta.get("id", "")).upper()
        graph[spec_id] = [str(d).upper() for d in (meta.get("depends_on") or [])]

    visited: set[str] = set()
    in_stack: set[str] = set()
    path: list[str] = []
    cycles: list[list[str]] = []
    seen_cycle_keys: set[tuple[str, ...]] = set()

    def dfs(node: str) -> None:
        visited.add(node)
        in_stack.add(node)
        path.append(node)
        for neighbor in graph.get(node, []):
            if neighbor in in_stack:
                idx = path.index(neighbor)
                cycle = path[idx:] + [neighbor]
                # Canonicalize rotation to avoid duplicate cycle reports
                core = cycle[:-1]
                min_pos = core.index(min(core))
                canonical = tuple(core[min_pos:] + core[:min_pos])
                if canonical not in seen_cycle_keys:
                    seen_cycle_keys.add(canonical)
                    cycles.append(cycle)
            elif neighbor not in visited and neighbor in graph:
                dfs(neighbor)
        path.pop()
        in_stack.remove(node)

    for node in sorted(graph.keys()):
        if node not in visited:
            dfs(node)

    return cycles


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

    blocks_map = build_reverse_dependency_map(specs)
    cycles = find_dependency_cycles(specs)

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

    if cycles:
        print(f"\n[ ! CIRCULAR DEPENDENCIES DETECTED ! ] ({len(cycles)})")
        for cycle in cycles:
            print(f"  * {' -> '.join(cycle)}")

    # 1. Approved (Ready for implementation)
    print(f"\n[ APPROVED - Ready to Implement ] ({len(by_status['approved'])})")
    if by_status["approved"]:
        for path, meta in by_status["approved"]:
            spec_id = str(meta.get("id", "N/A")).upper()
            unmet = get_unmet_dependencies(meta, status_map)
            dep_badge = f" [BLOCKED by: {', '.join(unmet)}]" if unmet else " [READY]"
            downstream = blocks_map.get(spec_id, [])
            blocks_badge = f" [blocks: {', '.join(downstream)}]" if downstream else ""
            print(f"  * {spec_id}: {meta.get('title', 'Untitled')}{dep_badge}{blocks_badge} -> {path}")
    else:
        print("  (None)")

    # 2. Drafts (Awaiting review or elaboration)
    print(f"\n[ DRAFT - In Definition / Review ] ({len(by_status['draft'])})")
    if by_status["draft"]:
        for path, meta in by_status["draft"]:
            spec_id = str(meta.get("id", "N/A")).upper()
            deps = meta.get("depends_on") or []
            dep_info = f" (depends_on: {', '.join(deps)})" if deps else ""
            downstream = blocks_map.get(spec_id, [])
            blocks_badge = f" [blocks: {', '.join(downstream)}]" if downstream else ""
            print(f"  * {spec_id}: {meta.get('title', 'Untitled')}{dep_info}{blocks_badge} -> {path}")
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

    active_total = len(by_status["approved"]) + len(by_status["draft"]) + len(by_status["completed"])
    completed_count = len(by_status["completed"])
    pct = int(round((completed_count / active_total) * 100)) if active_total else 0

    print("----------------------------------------------------------------------")
    print(f"Progress: {completed_count}/{active_total} active specs completed ({pct}%) | Next recommended Spec ID: {next_id}\n")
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
    if spec_id in depends_on:
        print(f"Error: Specification '{spec_id}' cannot depend on itself.", file=sys.stderr)
        return 1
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

    cycles = find_dependency_cycles(specs)
    relevant_cycles = [c for c in cycles if target_id in c]
    if relevant_cycles:
        for cycle in relevant_cycles:
            print(f"ERROR: Circular dependency detected: {' -> '.join(cycle)}", file=sys.stderr)
        return 1

    unmet = get_unmet_dependencies(target_meta, status_map)
    if unmet:
        print(f"ERROR: Specification '{target_id}' has unmet dependencies that are not yet 'completed': {', '.join(unmet)}", file=sys.stderr)
        return 1

    blocks_map = build_reverse_dependency_map(specs)
    downstream = blocks_map.get(target_id, [])
    print(f"OK: Specification '{target_id}' is approved and all dependencies are satisfied.")
    if downstream:
        print(f"Info: Completing '{target_id}' will unblock downstream spec(s): {', '.join(downstream)}")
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


def _strip_html_comments(text: str) -> str:
    """Remove HTML comments (<!-- ... -->) from markdown text."""
    return re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)


def _split_markdown_sections(body: str) -> dict[str, str]:
    """Split markdown body into heading -> section content (until next heading of same/higher level)."""
    lines = body.splitlines()
    headings: list[tuple[int, int, str]] = []
    for idx, line in enumerate(lines):
        m = re.match(r"^(#{2,3})\s+(.+?)\s*$", line)
        if m:
            headings.append((idx, len(m.group(1)), m.group(2).strip()))

    sections: dict[str, str] = {}
    for i, (start_idx, level, title) in enumerate(headings):
        end_idx = len(lines)
        for next_idx, next_level, _ in headings[i + 1:]:
            if next_level <= level:
                end_idx = next_idx
                break
        sections[title] = "\n".join(lines[start_idx + 1:end_idx])
    return sections


def _find_section_content(sections: dict[str, str], prefix_pattern: str) -> str | None:
    """Find first section whose heading matches prefix_pattern (case-insensitive)."""
    regex = re.compile(prefix_pattern, re.IGNORECASE)
    for heading, content in sections.items():
        if regex.search(heading):
            return content
    return None


def scan_test_ac_coverage(tests_dir: Path, spec_id: str) -> dict[str, list[str]]:
    """Scan test files for annotations like 'Covers: SPEC-XXX AC-1' (or 'SPEC-XXX AC-1, AC-2').
    Returns mapping of AC-N -> sorted list of relative test file paths.
    """
    coverage: dict[str, set[str]] = {}
    if not tests_dir.exists():
        return {}

    spec_upper = spec_id.upper()
    spec_re = re.compile(re.escape(spec_upper), re.IGNORECASE)
    ac_re = re.compile(r"\b(AC-\d+)\b", re.IGNORECASE)

    for root, dirs, files in os.walk(tests_dir):
        dirs[:] = [d for d in dirs if d not in IGNORED_TEST_DIRS]
        for fname in files:
            if Path(fname).suffix in IGNORED_TEST_EXTENSIONS:
                continue
            full_path = Path(root) / fname
            try:
                content = full_path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            rel_path = str(full_path.relative_to(tests_dir))
            for line in content.splitlines():
                if spec_re.search(line):
                    for ac_match in ac_re.findall(line):
                        coverage.setdefault(ac_match.upper(), set()).add(rel_path)

    return {ac: sorted(paths) for ac, paths in sorted(coverage.items())}


def validate_spec(
    spec_path: Path,
    tests_dir: Path | None = None,
    check_tests: bool = False,
) -> dict:
    """Statically validate a specification for completeness, REQ->AC traceability,
    vague language, and optional AC->Test annotation coverage.
    """
    meta, body = parse_frontmatter(spec_path)
    spec_id = str(meta.get("id") or spec_path.stem).upper()
    errors: list[str] = []
    warnings: list[str] = []

    sections = _split_markdown_sections(body)

    # 1. Required sections non-empty (ignoring HTML comments)
    required_sections = [
        ("1. Context & Motivation", r"^1\.\s+"),
        ("2.1 Functional Requirements", r"^2\.1\b"),
        ("2.3 Edge Cases & Error Handling", r"^2\.3\b"),
        ("3. Non-Goals & Boundaries", r"^3\.\s+"),
        ("4. Acceptance Criteria", r"^4\.\s+"),
        ("5. Verification & Test Strategy", r"^5\.\s+"),
    ]
    section_texts: dict[str, str] = {}
    for label, pattern in required_sections:
        raw = _find_section_content(sections, pattern)
        if raw is None:
            errors.append(f"Missing required section: '{label}'")
            section_texts[label] = ""
        else:
            cleaned = _strip_html_comments(raw).strip()
            section_texts[label] = cleaned
            if not cleaned:
                errors.append(f"Section '{label}' is empty (only comments or whitespace).")

    # Check Section 5 fields aren't all blank labels
    sec5 = section_texts.get("5. Verification & Test Strategy", "")
    if sec5:
        non_empty_values = [
            line for line in sec5.splitlines()
            if line.strip() and not re.match(r"^\s*-\s*\*\*[^*]+\*\*:\s*$", line)
        ]
        if not non_empty_values:
            errors.append("Section '5. Verification & Test Strategy' has no populated values.")

    # 2. Check for unfilled template placeholders
    body_no_comments = _strip_html_comments(body)
    for line_no, line in enumerate(body_no_comments.splitlines(), start=1):
        for pat in PLACEHOLDER_PATTERNS:
            if pat.search(line):
                errors.append(f"Unfilled template placeholder detected: '{line.strip()}'")
                break

    # 3. Extract REQ-X from Section 2.1 and AC-X (with REQ refs) from Section 4
    req_section = section_texts.get("2.1 Functional Requirements", "")
    ac_section = section_texts.get("4. Acceptance Criteria", "")

    req_ids: list[str] = []
    req_lines: dict[str, str] = {}
    for line in req_section.splitlines():
        m = re.match(r"^\s*[-*]\s*(?:\*\*)?(REQ-\d+)(?:\*\*)?\s*:(.*)$", line, re.IGNORECASE)
        if m:
            rid = m.group(1).upper()
            if rid not in req_lines:
                req_ids.append(rid)
            req_lines[rid] = m.group(2).strip()

    ac_ids: list[str] = []
    ac_to_reqs: dict[str, list[str]] = {}
    ac_lines: dict[str, str] = {}
    for line in ac_section.splitlines():
        m = re.match(r"^\s*[-*]\s*(?:\*\*)?(AC-\d+)(?:\*\*)?(.*)$", line, re.IGNORECASE)
        if m:
            aid = m.group(1).upper()
            rest = m.group(2).strip()
            if aid not in ac_lines:
                ac_ids.append(aid)
            ac_lines[aid] = rest
            referenced = sorted(set(r.upper() for r in re.findall(r"\bREQ-\d+\b", rest, re.IGNORECASE)))
            ac_to_reqs[aid] = referenced

    if not req_ids:
        errors.append("No numbered functional requirements (REQ-1, REQ-2, ...) found in Section 2.1.")
    if not ac_ids:
        errors.append("No numbered acceptance criteria (AC-1, AC-2, ...) found in Section 4.")

    # Check REQ -> AC coverage
    covered_reqs: set[str] = set()
    req_set = set(req_ids)
    for aid in ac_ids:
        refs = ac_to_reqs.get(aid, [])
        if not refs:
            errors.append(f"{aid} does not reference any REQ-X (expected e.g. '(covers REQ-1)').")
        for r in refs:
            if r not in req_set:
                errors.append(f"{aid} references unknown requirement '{r}' (not defined in Section 2.1).")
            else:
                covered_reqs.add(r)

    uncovered_reqs = [r for r in req_ids if r not in covered_reqs]
    for r in uncovered_reqs:
        errors.append(f"Requirement {r} is not covered by any Acceptance Criterion (AC-X).")

    # 4. Vague / untestable wording check in REQ and AC lines
    vague_findings: list[dict[str, str]] = []
    for item_id, text in list(req_lines.items()) + list(ac_lines.items()):
        if MEASURABLE_THRESHOLD_RE.search(text):
            continue
        for term in VAGUE_TERMS:
            if re.search(rf"\b{re.escape(term)}\b" if term.isalpha() else re.escape(term), text, re.IGNORECASE):
                warnings.append(f"{item_id} contains vague term '{term}' without a measurable threshold.")
                vague_findings.append({"id": item_id, "term": term})
                break

    # 5. Optional AC -> Test coverage check
    test_coverage: dict[str, list[str]] = {}
    uncovered_acs: list[str] = []
    if check_tests:
        tdir = tests_dir or Path(DEFAULT_TESTS_DIR)
        test_coverage = scan_test_ac_coverage(tdir, spec_id)
        for aid in ac_ids:
            if aid not in test_coverage:
                uncovered_acs.append(aid)
                errors.append(f"{aid} has no test referencing '{spec_id} {aid}' in '{tdir}'.")

    return {
        "spec_id": spec_id,
        "spec_file": str(spec_path),
        "status": str(meta.get("status", "draft")).lower(),
        "requirements": req_ids,
        "acceptance_criteria": ac_ids,
        "uncovered_requirements": uncovered_reqs,
        "vague_findings": vague_findings,
        "test_coverage": test_coverage if check_tests else None,
        "uncovered_acceptance_criteria": uncovered_acs if check_tests else None,
        "errors": errors,
        "warnings": warnings,
    }


def cmd_validate(args):
    """Validate a specification's structure, REQ->AC traceability, and optional test coverage."""
    specs_dir = Path(args.dir)
    target_id = args.id.upper()
    target_file, _ = find_spec_by_id(specs_dir, target_id)

    if not target_file:
        print(f"ERROR: Specification '{target_id}' not found in '{specs_dir}'.", file=sys.stderr)
        return 1

    check_tests = bool(getattr(args, "check_tests", False))
    tests_dir = Path(getattr(args, "tests_dir", DEFAULT_TESTS_DIR) or DEFAULT_TESTS_DIR)
    strict = bool(getattr(args, "strict", False))
    as_json = bool(getattr(args, "json", False))

    result = validate_spec(target_file, tests_dir=tests_dir, check_tests=check_tests)
    passed = len(result["errors"]) == 0 and (not strict or len(result["warnings"]) == 0)
    result["passed"] = passed

    if as_json:
        print(json.dumps(result, indent=2))
        return 0 if passed else 1

    print(f"\n=== SDD VALIDATION: {result['spec_id']} ({target_file}) ===")
    print(
        f"Summary: {len(result['requirements'])} REQ(s), "
        f"{len(result['acceptance_criteria'])} AC(s) | "
        f"Errors: {len(result['errors'])}, Warnings: {len(result['warnings'])}"
    )
    if check_tests:
        total_acs = len(result["acceptance_criteria"])
        covered_acs = total_acs - len(result["uncovered_acceptance_criteria"] or [])
        print(f"Test Traceability: {covered_acs}/{total_acs} AC(s) referenced in '{tests_dir}'")

    if result["errors"]:
        print("\n[ ERRORS ]")
        for err in result["errors"]:
            print(f"  x {err}")

    if result["warnings"]:
        print("\n[ WARNINGS ]")
        for warn in result["warnings"]:
            print(f"  ! {warn}")

    if passed:
        print(f"\nOK: {result['spec_id']} passed validation.")
        return 0

    print(f"\nFAILED: {result['spec_id']} did not pass validation.", file=sys.stderr)
    return 1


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

    # validate
    p_validate = subparsers.add_parser("validate", help="Validate spec structure, REQ->AC traceability, and optional test annotations")
    p_validate.add_argument("--id", required=True, help="Spec ID to validate (e.g. SPEC-001)")
    p_validate.add_argument("--dir", default=DEFAULT_SPECS_DIR, help="Path to specs directory")
    p_validate.add_argument("--check-tests", action="store_true", help="Also verify every AC-X is referenced in tests/")
    p_validate.add_argument("--tests-dir", default=DEFAULT_TESTS_DIR, help="Path to tests directory (used with --check-tests)")
    p_validate.add_argument("--strict", action="store_true", help="Treat warnings (e.g. vague wording) as validation errors")
    p_validate.add_argument("--json", action="store_true", help="Output validation report as JSON")
    p_validate.set_defaults(func=cmd_validate)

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
