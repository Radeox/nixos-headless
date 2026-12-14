# Brownfield Adoption Guide (Existing Codebases)

Use this guide when introducing SDD into an **existing** repository that does not yet have `specs/` or architectural reference docs (`docs/`).

---

## Core Principle: Incremental, Not Boiling the Ocean

Do **not** reverse-engineer the entire legacy codebase into specs before shipping value. Instead:
1. Capture a concise architecture & conventions reference once.
2. Write specs for **new features** and **active refactors** going forward.
3. Only write a baseline spec for a legacy module when you are about to modify or replace it (then supersede or depend on it cleanly).

---

## Step 1: Lightweight Codebase Reconnaissance

Before drafting the first spec in an existing repo, inspect:
- **Directory layout & entry points** (modules, services, routes, CLI commands).
- **Tech stack & conventions** (language/framework versions, formatting/linting, error-handling patterns, DI/state patterns).
- **Existing test suite** (runner command, test directory layout, fixtures/factories, current coverage if measurable).
- **Git hygiene** (confirm `.sdd_test_checkpoint.json` is in `.gitignore`).

If no architecture doc exists yet, propose creating a concise `docs/architecture.md` (1–2 pages covering stack, module boundaries, data layer, and coding/testing conventions) so future specs can reference it via `refs: [docs/architecture.md]`.

---

## Step 2: Optional Coverage Baseline

If the repository already has a test suite with coverage reporting, lock in the current coverage floor so new specs ratchet quality upward without forcing an immediate backfill:

```bash
python3 <skill_dir>/scripts/sdd_helper.py coverage-init --pct <current_pct> [--scope <scope>]
```

---

## Step 3: Integration-Aware Specifications

When drafting a spec in an existing codebase (Track A), pay extra attention to integration boundaries:

- **Section 1 (Why) & `refs:`**: Link relevant existing docs, schemas, or modules in `refs:` so Track B reads them before planning.
- **Section 2.2 (Data Models, Schemas & Contracts)**: Explicitly note backwards-compatibility constraints, DB migrations, or existing interfaces being extended.
- **Section 3 (Non-Goals & Boundaries)**: Explicitly list **both**:
  - **Existing Integration Touchpoints** (existing files/services this spec is authorized to modify or hook into).
  - **Protected Boundaries** (legacy modules/files that MUST NOT be touched).
- **Section 5 (Verification & Test Strategy)**: Reuse the existing test runner and conventions; note whether characterization tests are needed before changing legacy code.

---

## Step 4: Modifying Legacy Behavior Safely

If you must refactor or replace undocumented legacy behavior:
1. Add characterization tests in `tests/` capturing the preserved behavior (or specify the preserved contracts explicitly as `REQ-X` / `AC-X` in the new spec).
2. If the refactor deletes dead/covered code and legitimately lowers overall coverage percentage, set `allow_coverage_drop: true` in the spec frontmatter (with user approval) so `close` can recalibrate the baseline cleanly.
