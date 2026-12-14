---
name: activate-sdd
description: >-
  Enforces Spec-Driven Development (SDD) workflow: guides the user to define
  unambiguous specifications in specs/ (with dependency tracking and doc references),
  deconstructs approved specs into bite-sized autonomous tasks, writes tests in tests/
  before code, and strictly enforces test and spec immutability during implementation.
  Trigger whenever the user mentions "sdd", "spec", "specification", "spec driven development",
  or asks to write/implement features following a specification.
---

# Spec-Driven Development (SDD) Skill

This skill enforces a disciplined, deterministic **Spec-Driven Development** lifecycle. It guarantees that requirements are captured in structured, immutable specifications, verified with automated tests prior to implementation, and sealed with traceable git commits.

--------------------------------------------------------------------------------

## Cardinal Rules (Non-Negotiable)

1. **Spec Immutability & Cryptographic Locking**:
   Once a specification is approved by the user (`status: approved`), its body (**Why**, **What**, **Boundaries**, **Acceptance Criteria**, and **Verification & Test Strategy**) is **FROZEN**. When entering the Red-Green loop, `freeze-tests --spec SPEC-XXX` records the SHA-256 checksum of the spec file alongside the test files. The spec must never be altered during implementation; the only modification permitted is marking `status: completed` and setting `completed_at` via `close` upon final completion.
2. **Dependency Order (`depends_on`)**:
   A specification cannot be implemented until all specifications listed in its `depends_on` frontmatter field have `status: completed`.
3. **Clean Git Working Tree**:
   Before creating a new specification OR implementing an approved specification, the git working directory MUST be clean (`verify-clean`). Never start drafting a spec or coding features on top of uncommitted changes.
4. **Interactive Startup**:
   When this skill is invoked, the agent MUST check existing specs (`sdd_helper.py list`) and ask the user whether to **create a new spec** or **implement an approved spec**.
5. **End-to-End Traceability (`REQ-X` $\rightarrow$ `AC-X` $\rightarrow$ Tests)**:
   - Every functional requirement in the spec MUST be numbered (`REQ-1`, `REQ-2`, ...).
   - Every Acceptance Criterion (`AC-1`, `AC-2`, ...) MUST explicitly reference which `REQ-X` it covers, and MUST include at least one negative/edge-case criterion.
   - Every task in the Task Decomposition Plan MUST state which `AC-X` items it fulfills.
   - Every test function/case in `tests/` MUST reference the spec and criterion it verifies (e.g., via test name, docstring, or comment: `# Covers: SPEC-XXX AC-1`).
6. **Plan Approval Before Action**:
   Before writing any tests or code for an approved spec, the agent MUST deconstruct the spec into discrete, autonomous tasks (mapped to `AC-1..N`) and present the plan to the user for explicit approval.
7. **All Tests in `tests/`**:
   All tests MUST reside in `tests/`. For greenfield repositories where no test runner exists yet, a Phase 0 Bootstrap (or Task 0 of `SPEC-001`) must initialize the test runner and add `.sdd_test_checkpoint.json` to `.gitignore` before entering the Red-Green loop.
8. **Test Immutability & Commit Freeze**:
   Once proposed tests are written and verified failing (Red phase), test files MUST be **LOCKED** via `freeze-tests --spec SPEC-XXX` AND immediately committed to git (`test(SPEC-XXX): add failing tests for <feature/task>`). Only `tests/` files are included in this commit (`git commit -m "..." -- tests/`). Under NO circumstances may the agent alter, relax, delete, or comment out test assertions to make tests pass during the Green phase. Across multi-task loops, `freeze-tests` verifies that previously frozen test files and the locked spec file were not altered while adding new task tests.
9. **Zero Silent Workarounds & Amendment Protocol**:
   If an insurmountable blocker, contradictory requirement, or test flaw is encountered during coding, the agent MUST **STOP IMMEDIATELY** and escalate to the user. Never patch tests or specs unilaterally.
   - **Amending an in-progress (`approved`) spec**: Only after explicit user authorization may the agent revert the spec to `status: draft`, update the spec, obtain re-approval (`approve --id SPEC-XXX`), update tests if needed, and re-lock via `freeze-tests --spec SPEC-XXX --force`.
   - **Evolving a `completed` spec**: Completed specs are historical records and MUST NEVER be reopened or edited. To change or replace behavior from a completed spec, scaffold a new spec `SPEC-YYY` with `--supersedes SPEC-XXX` (and `--depends-on SPEC-XXX` if incremental).
10. **Traceable Commits (Per-Task Test Commits + Single Implementation Commit)**:
    SDD enforces clean git history across two commit types:
    - **Test Commit (Red phase of each task)**: Commits *only* the newly written failing tests in `tests/` to freeze them before coding:
      ```text
      test(SPEC-XXX): add failing tests for <task/feature>
      ```
    - **Single Implementation & Closing Commit (End of spec)**: Production code across all tasks of the spec is kept uncommitted during the task loop and sealed together with the completed spec in **1 single clean commit** at Step 4:
      ```text
      feat(SPEC-XXX): <description>

      Closes: SPEC-XXX
      ```

--------------------------------------------------------------------------------

## Helper CLI Utility

The skill includes a zero-dependency helper script located at:
`skills/sdd/scripts/sdd_helper.py` (or `.agents/plugins/sdd/skills/sdd/scripts/sdd_helper.py`).

Common commands:
- `python3 <skill_dir>/scripts/sdd_helper.py list` : List all specs grouped by status (showing `[READY]`, `[BLOCKED by: ...]`, `[blocks: ...]`, `[SUPERSEDED by SPEC-YYY]`, circular dependency warnings, and overall completion progress).
- `python3 <skill_dir>/scripts/sdd_helper.py new --title "<Title>" [--depends-on SPEC-001] [--supersedes SPEC-001] [--refs docs/...] [--verify-clean]` : Scaffold a new spec from `resources/spec-template.md` with auto-incremented ID, dependencies, supersedes link, and doc references.
- `python3 <skill_dir>/scripts/sdd_helper.py validate --id SPEC-XXX [--check-tests --tests-dir tests] [--strict] [--json]` : Statically validate required sections, unfilled template placeholders, 100% `REQ-X` $\rightarrow$ `AC-X` coverage, vague/untestable wording, and (with `--check-tests`) `AC-X` $\rightarrow$ test annotation traceability.
- `python3 <skill_dir>/scripts/sdd_helper.py approve --id SPEC-XXX` : Mark a draft specification as `approved` (freezing its body).
- `python3 <skill_dir>/scripts/sdd_helper.py check-deps --id SPEC-XXX` : Verify a spec is `approved`, has no circular dependencies, and all its `depends_on` specs are `completed`.
- `python3 <skill_dir>/scripts/sdd_helper.py verify-clean` : Ensure git working directory is clean before starting spec creation or implementation (ignores `.sdd_test_checkpoint.json`).
- `python3 <skill_dir>/scripts/sdd_helper.py freeze-tests --dir tests --spec SPEC-XXX [--commit]` : Lock test files and the `SPEC-XXX` checksum in `.sdd_test_checkpoint.json` before coding (protects previously frozen tests and the spec across tasks; `--commit` commits only `tests/` to git).
- `python3 <skill_dir>/scripts/sdd_helper.py check-tests --dir tests` : Verify that neither frozen test files nor the locked spec file have been tampered with.
- `python3 <skill_dir>/scripts/sdd_helper.py coverage-init --pct 80.0 [--scope backend]` : (Optional) Initialize `.sdd_coverage_baseline.json` to enable Coverage Ratcheting for a scope (e.g., `default`, `backend`, `frontend_logic`).
- `python3 <skill_dir>/scripts/sdd_helper.py coverage-check --pct 82.5 [--scope backend] [--spec SPEC-XXX]` : Verify coverage has not dropped below baseline and ratchet up if improved.
- `python3 <skill_dir>/scripts/sdd_helper.py close --id SPEC-XXX --tests tests/test_foo.py [--coverage 82.5 --coverage-scope default]` : Verify spec checksum integrity (and coverage ratchet if `.sdd_coverage_baseline.json` exists), update spec to `completed`, and remove the test checkpoint file.

--------------------------------------------------------------------------------

## Standard Workflow

### Phase 0: Interactive Startup & Triage

1. Execute `python3 <skill_dir>/scripts/sdd_helper.py list` to inspect existing specs.
2. If adopting SDD in an **existing (brownfield) codebase** that has no `specs/` or architectural `docs/` yet, consult `resources/brownfield.md` before drafting the first spec.
3. Prompt the user with options:
   * **Option 1: Create a new specification** (or supersede an existing completed spec)
   * **Option 2: Implement an existing approved specification** (display list of available `[READY]` approved specs).

---

### Track A: Creating a New Specification

1. **Pre-flight Check (Clean Working Tree)**:
   Before drafting or scaffolding a new spec, verify that the git working directory is clean:
   ```bash
   python3 <skill_dir>/scripts/sdd_helper.py verify-clean
   ```
   If uncommitted changes exist, inform the user and request that they be committed, stashed, or reverted before creating a new spec.
2. **Information Gathering & Clarification Pass**:
   Consult any architectural documentation (`docs/`) and interview the user if needed to capture the 5 mandatory sections defined in `resources/spec-template.md`:
   - **1. Context & Motivation (Why)**: Problem statement and motivation.
   - **2. Requirements & Behavior (What)**:
     - *2.1 Functional Requirements*: Numbered `REQ-1`, `REQ-2`, ...
     - *2.2 Data Models, Schemas & Contracts*: Explicit inputs, outputs, types, payloads, database schema changes, or API contracts.
     - *2.3 Edge Cases & Error Handling*: Boundary conditions, failure modes, and error responses.
   - **3. Non-Goals & Boundaries (What NOT to do)**: Explicit out-of-scope items and architectural constraints (and in brownfield repos, explicit integration touchpoints vs. protected files).
   - **4. Acceptance Criteria**: Measurable `Given... When... Then...` criteria (`AC-1`, `AC-2`, ...) mapped to `REQ-X`, including at least one negative/edge-case criterion.
   - **5. Verification & Test Strategy**: Test levels (unit/integration/E2E), target test files in `tests/`, required fixtures/mocks, and test runner command.
   - **Clarification Pass (Before Freezing)**: Because approved specs are cryptographically frozen, explicitly surface and resolve any ambiguous requirements, open design trade-offs, or unspecified edge cases with the user *before* finalizing the draft (prefer structured multiple-choice questions via `ask_question` when discrete options exist).
3. **Scaffold Spec File**:
   Run:
   ```bash
   python3 <skill_dir>/scripts/sdd_helper.py new --title "<Short Title>" [--depends-on SPEC-001] [--supersedes SPEC-001] [--refs docs/features/foo.md] --verify-clean
   ```
   This creates `specs/SPEC-XXX-<slug>.md` with frontmatter `status: draft`.
4. **Draft & Run Pre-Approval Quality Gate**:
   Populate the template sections and run the automated validator before showing the user:
   ```bash
   python3 <skill_dir>/scripts/sdd_helper.py validate --id SPEC-XXX
   ```
   Fix all validation errors (missing sections, unfilled placeholders, uncovered `REQ-X`, missing `REQ-X` references on `AC-X`) and address vague-wording warnings before presenting the draft.
5. **User Review & Approval (with Lean Review Summary)**:
   Upload the draft spec to Chopper (`https://chopper.radeox.it`) for mobile-friendly review using the credentials stored in `${XDG_CONFIG_HOME:-$HOME/.config}/sdd/.env` (falling back to `<skill_dir>/../../.env`), containing `CHOPPER_URL` and `CHOPPER_API_KEY`:
   ```bash
   for f in "${XDG_CONFIG_HOME:-$HOME/.config}/sdd/.env" "<skill_dir>/../../.env"; do
     [ -f "$f" ] && { set -a && source "$f" && set +a; break; }
   done
   curl -sS -w "\n%{http_code}" -X POST \
     -H "Authorization: Bearer $CHOPPER_API_KEY" \
     -F "file=@specs/SPEC-XXX-<slug>.md" \
     "${CHOPPER_URL:-https://chopper.radeox.it}/api/specs"
   ```
   *(If revising an already-uploaded draft, update it in place with `-X PUT "${CHOPPER_URL:-https://chopper.radeox.it}/api/specs/<id>"`.)*
   - **On success (`200`/`201`)**: Present the draft to the user with **both** the local file path (`specs/SPEC-XXX-<slug>.md`) and the returned Chopper preview `url` (omit `raw_url` since the preview topbar already includes a raw link).
   - **On error (never block review)**:
     - If neither `${XDG_CONFIG_HOME:-$HOME/.config}/sdd/.env` nor `<skill_dir>/../../.env` exists, or `CHOPPER_API_KEY` is missing, explicitly inform the user that the Chopper API key is missing in `~/.config/sdd/.env` and continue with the local file path.
     - If Chopper returns `401 Unauthorized`, explicitly inform the user that the configured `CHOPPER_API_KEY` is invalid and continue with the local file path.
     - If Chopper does not respond or returns another error, inform the user briefly and continue with the local file path.
   - Alongside the spec link(s), include a concise **Review Summary**:
     - **Key Decisions & Rationale**: Top 2–3 architectural/behavioral choices and why.
     - **Watch-Outs / Items to Verify**: Edge cases, breaking changes, or integration risks the user should double-check before freezing.
     - **Status Line**: `SPEC-XXX: <N> REQs, <M> ACs | Deps: <deps or None> | Progress: <completed>/<total> active specs`
     - **Options**: Approve & freeze, Modify section, or Clarify open trade-offs.
   Once the user approves the spec, run:
   ```bash
   python3 <skill_dir>/scripts/sdd_helper.py approve --id SPEC-XXX
   ```
   The spec is now `status: approved` and **FROZEN**.

---

### Track B: Implementing an Approved Specification

Follow these sequential steps strictly:

#### Step 1: Pre-flight Verification
1. Run `python3 <skill_dir>/scripts/sdd_helper.py verify-clean` to ensure the git working tree has no uncommitted changes.
2. Run `python3 <skill_dir>/scripts/sdd_helper.py check-deps --id SPEC-XXX` to verify that `status: approved` and all `depends_on` specs are `completed`.
3. Read the target spec in `specs/` and all files listed in its `refs:` frontmatter in full.

#### Step 2: Spec Analysis & Task Decomposition Plan
1. Deconstruct the specification into autonomous, ordered tasks.
2. Each task must define:
   - **Target functionality & covered criteria**: Explicit list of `REQ-X` and `AC-X` covered by the task.
   - **Test files to be added in `tests/`**: Prefer separate test files per task so previously frozen test files remain untouched across incremental freezes.
   - **Expected behavior**: What the test will assert and what production code will be created/updated.
   - Ensure 100% of `AC-1..N` in the spec are assigned to at least one task.
3. **Present the implementation plan to the user for explicit approval**, including:
   - **Key Implementation Decisions & Watch-Outs**: Any notable design choices, existing files touched, or integration risks.
   - **Status Line**: `SPEC-XXX: <N> tasks covering <M>/<M> ACs | Unblocks: <downstream specs or None>`
   DO NOT proceed to writing tests until the user reviews and approves the task breakdown.

#### Step 3: Per-Task Red-Green Implementation Loop

For each approved task:

1. **Write Tests (RED Phase)**:
   - Write unit or integration tests inside `tests/` corresponding strictly to the task's assigned `AC-X` items.
   - Annotate each test function/case with the criterion it covers (e.g., `# Covers: SPEC-XXX AC-1`).
   - Do NOT modify test files that were already frozen in previous tasks.
   - Run the project's test runner (as specified in Section 5 of the spec).
   - Confirm that the new tests **FAIL** for the expected reason (feature not yet implemented).
2. **Freeze & Commit Tests**:
   - Lock both `tests/` and the `SPEC-XXX` file checksum, and commit **only** `tests/` to git:
     ```bash
     python3 <skill_dir>/scripts/sdd_helper.py freeze-tests --dir tests --spec SPEC-XXX --commit
     ```
     *(Or run `freeze-tests --dir tests --spec SPEC-XXX` followed by `git add tests/ && git commit -m "test(SPEC-XXX): add failing tests for <task description>" -- tests/`).*
   - Scoping the commit to `-- tests/` ensures that any uncommitted production code from earlier tasks remains unstaged in the working tree until the single closing commit in Step 4.
   - From this exact moment, **tests in `tests/` and the spec file are read-only and immutable**.
3. **Implement Production Code (GREEN Phase)**:
   - Implement production code to fulfill the task requirements. Do NOT commit production code yet.
   - Run the test suite until the new tests (and all previous task tests) pass.
   - Run:
     ```bash
     python3 <skill_dir>/scripts/sdd_helper.py check-tests --dir tests
     ```
     Ensure zero modifications occurred to frozen tests or the locked spec file. If modified, revert unauthorized changes immediately.
4. **Escalation & Amendment Protocol**:
   - If tests fail because of a genuine bug in the test itself or an ambiguity/flaw in the spec:
     - **STOP IMMEDIATELY**. Do NOT edit the test or spec unilaterally.
     - Explain the exact discrepancy to the user and request authorization.
     - Only if the user explicitly authorizes an amendment: update the spec/test as instructed and re-lock using `freeze-tests --dir tests --spec SPEC-XXX --force --commit`.

#### Step 4: Full Suite Verification & Single Closing Commit
1. Run the entire test suite across `tests/` to guarantee zero regressions.
2. Run `python3 <skill_dir>/scripts/sdd_helper.py check-tests --dir tests` one final time.
3. Run `python3 <skill_dir>/scripts/sdd_helper.py validate --id SPEC-XXX --check-tests --tests-dir tests` to confirm every `AC-X` is traced to at least one test annotation in `tests/`.
4. Close the spec:
   ```bash
   python3 <skill_dir>/scripts/sdd_helper.py close --id SPEC-XXX --tests tests/Feature/MyTest.php [--coverage <pct>]
   ```
   This verifies the spec was not tampered with during implementation, enforces the coverage ratchet if `.sdd_coverage_baseline.json` exists (updating the baseline if coverage increased; for authorized refactoring specs that delete covered code, set `allow_coverage_drop: true` in spec frontmatter or pass `--allow-coverage-drop`), marks `status: completed`, records `completed_at: YYYY-MM-DD`, populates `test_files`, and deletes `.sdd_test_checkpoint.json`.
5. Execute **1 single atomic closing git commit** containing all production code changes, the completed spec (and `.sdd_coverage_baseline.json` if used):
   ```bash
   git add specs/ <source_files>
   git commit -m "feat(SPEC-XXX): <Concise summary>

   Closes: SPEC-XXX"
   ```
6. Confirm to the user that the specification is fully implemented, verified, and committed.
