# SDD (Spec-Driven Development) Plugin for Antigravity

[![Antigravity Compatible](https://img.shields.io/badge/Antigravity-Plugin-blue)](https://github.com/google-deepmind)

A formal, deterministic **Spec-Driven Development (SDD)** plugin for Google Antigravity. It enforces structured 5-section specifications, end-to-end requirement traceability (`REQ-X` $\rightarrow$ `AC-X` $\rightarrow$ Tests), dependency ordering (`depends_on`), spec evolution (`supersedes`), architecture reference linking (`refs`), plan approval, cryptographic spec and test immutability during coding, and clean atomic git commits.

---

## Philosophy & Core Principles

1. **Specs as the Source of Truth**:
   Every non-trivial feature or change begins with a structured specification stored in `specs/SPEC-XXX-<slug>.md` scaffolded from `skills/sdd/resources/spec-template.md`.
2. **Cryptographic Spec & Test Immutability**:
   Once reviewed and approved by the user (`sdd_helper.py approve --id SPEC-XXX`), the spec body is **frozen**. When entering the Red-Green loop, `freeze-tests --spec SPEC-XXX` stores the SHA-256 hashes of both `tests/` and the approved spec file in `.sdd_test_checkpoint.json`. Furthermore, a spec cannot be implemented until all specs listed in its `depends_on` field are `completed`.
3. **End-to-End Traceability (`REQ-X` $\rightarrow$ `AC-X` $\rightarrow$ Tests)**:
   Functional requirements are numbered (`REQ-1`, `REQ-2`), Acceptance Criteria (`AC-1`, `AC-2`) explicitly state which `REQ-X` they cover (including negative/edge cases), tasks map to `AC-X`, and test functions annotate `# Covers: SPEC-XXX AC-X`.
4. **Clean Git Working Tree**:
   The git working directory must be clean before creating a new specification or implementing an approved one (`verify-clean`).
5. **Plan Approval**:
   Before writing tests or code, the agent decomposes the specification into autonomous, bite-sized tasks mapped to `AC-1..N` and seeks user approval.
6. **Test-First Red-Green Discipline & Scoped Test Commits**:
   Tests are written inside `tests/` based strictly on Acceptance Criteria. Once verified failing (Red), tests are **locked via checkpoint AND committed to git** (`git commit -m "test(SPEC-XXX): ..." -- tests/`). The agent cannot alter tests or the spec during the coding phase.
7. **Zero Silent Workarounds & Spec Evolution Protocol**:
   If an insurmountable ambiguity or test bug is discovered during implementation, the agent must stop and escalate to the user. Completed specs are never mutated; future changes create a new spec with `supersedes: SPEC-XXX`.
8. **Clean Commit History (Per-Task Test Commits + 1 Single Closing Commit)**:
   - Failing tests are committed per task in the Red phase (`test(SPEC-XXX): add failing tests for <task>`), scoped strictly to `tests/`.
   - All production code across tasks and the completed spec are sealed in **1 single clean commit** upon spec completion:

   ```text
   feat(SPEC-XXX): <description>

   Closes: SPEC-XXX
   ```

---

## Spec Format

All specs live in `specs/` in the project root and follow `skills/sdd/resources/spec-template.md`:

```markdown
---
id: SPEC-001
title: "User Authentication with JWT"
status: draft # Options: draft | approved | completed | superseded | rejected
depends_on: []
supersedes: null
refs:
  - docs/features/auth-and-permissions.md
created_at: 2026-11-05
completed_at: null
test_files: []
---

# SPEC-001: User Authentication with JWT

## 1. Context & Motivation (Why)

Why is this feature needed? What problem does it solve?

## 2. Requirements & Behavior (What)

### 2.1 Functional Requirements

- **REQ-1**: Authenticate valid user credentials and issue a signed JWT.
- **REQ-2**: Reject invalid credentials with HTTP 401.

### 2.2 Data Models, Schemas & Contracts

Explicit inputs, outputs, types, payloads, database schema changes, or API contracts.

### 2.3 Edge Cases & Error Handling

Explicit failure modes, boundary values, invalid inputs, timeouts, and error responses.

## 3. Non-Goals & Boundaries (What NOT to do)

Explicit boundaries, out-of-scope details, and architectural constraints.

## 4. Acceptance Criteria

- **AC-1** (covers REQ-1): Given valid credentials, when POST /login, then return 200 OK with JWT token.
- **AC-2** (covers REQ-2): Given invalid credentials, when POST /login, then return 401 Unauthorized.

## 5. Verification & Test Strategy

- **Test Levels**: Integration
- **Target Test Files**: `tests/test_auth.py`
- **Mocks / Fixtures Needed**: In-memory SQLite user fixture
- **Test Runner Command**: `pytest`
```

---

## Helper Utility (`sdd_helper.py`)

A zero-dependency Python script is provided at `skills/sdd/scripts/sdd_helper.py`:

| Command                                                                                                                                                | Description                                                                                                                                      |
| :----------------------------------------------------------------------------------------------------------------------------------------------------- | :----------------------------------------------------------------------------------------------------------------------------------------------- |
| `python3 skills/sdd/scripts/sdd_helper.py list`                                                                                                        | Lists all specs grouped by status (`approved`, `draft`, `completed`, `superseded`, `rejected`), readiness (`[READY]` / `[BLOCKED]`), downstream impact (`[blocks: ...]`), circular dependency warnings, completion progress, and next ID |
| `python3 skills/sdd/scripts/sdd_helper.py new --title "My Feature" [--depends-on SPEC-001] [--supersedes SPEC-001] [--refs docs/...] [--verify-clean]` | Scaffolds a new spec file in `specs/SPEC-XXX-<slug>.md` from `resources/spec-template.md`                                                        |
| `python3 skills/sdd/scripts/sdd_helper.py validate --id SPEC-XXX [--check-tests --tests-dir tests] [--strict] [--json]`                                | Statically validates required sections, unfilled placeholders, 100% `REQ-X` → `AC-X` coverage, vague wording, and optional `AC-X` → test coverage |
| `python3 skills/sdd/scripts/sdd_helper.py approve --id SPEC-XXX`                                                                                       | Marks a draft spec as `approved` (freezing its body for implementation)                                                                          |
| `python3 skills/sdd/scripts/sdd_helper.py check-deps --id SPEC-XXX`                                                                                    | Verifies spec is `approved`, has no circular dependencies, and all `depends_on` specs are `completed`                                            |
| `python3 skills/sdd/scripts/sdd_helper.py verify-clean`                                                                                                | Verifies that git working directory has no uncommitted changes before creating spec or starting coding                                           |
| `python3 skills/sdd/scripts/sdd_helper.py freeze-tests --dir tests --spec SPEC-XXX [--commit]`                                                         | Creates/updates cryptographic checksum snapshot of `tests/` and the `SPEC-XXX` file, and optionally commits `tests/` to git                      |
| `python3 skills/sdd/scripts/sdd_helper.py check-tests --dir tests`                                                                                     | Verifies that no frozen test file or locked spec file was modified, deleted, or added during coding                                              |
| `python3 skills/sdd/scripts/sdd_helper.py coverage-init --pct 80.0 [--scope backend]`                                                                  | (Optional) Initializes `.sdd_coverage_baseline.json` to enable Coverage Ratcheting per scope                                                     |
| `python3 skills/sdd/scripts/sdd_helper.py coverage-check --pct 82.5 [--scope backend]`                                                                 | Verifies coverage did not drop below baseline and raises the baseline when coverage improves                                                     |
| `python3 skills/sdd/scripts/sdd_helper.py close --id SPEC-XXX --tests tests/test_foo.py [--coverage 82.5]`                                             | Verifies spec integrity (and coverage ratchet if enabled), sets `status: completed`, records completion date, and removes the test checkpoint    |

---

## Workflow Lifecycle

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant Agent as Antigravity Agent
    participant Specs as specs/
    participant Tests as tests/
    participant Code as src/
    participant Git as Git Repo

    Note over User, Agent: Phase 0: Interactive Startup
    Agent->>User: "Do you want to create a new spec or implement an existing one?"

    alt Track A: Create Spec
        User->>Agent: "Create new spec for [feature]"
        Agent->>Git: verify-clean (ensure clean working tree)
        Agent->>Specs: Scaffold specs/SPEC-XXX.md from spec-template.md
        Agent->>Agent: Run Pre-Approval Quality Gate (sdd_helper.py validate)
        Agent->>User: Present draft spec + lean review summary
        User->>Agent: Approve spec
        Agent->>Specs: approve --id SPEC-XXX (status: approved, FROZEN)
    else Track B: Implement Spec
        User->>Agent: "Implement SPEC-XXX"
        Agent->>Git: verify-clean (ensure clean working tree)
        Agent->>Specs: check-deps --id SPEC-XXX
        Agent->>User: Propose Plan & Task Decomposition (mapped to AC-1..N)
        User->>Agent: Approve Plan

        loop For each Task
            Agent->>Tests: Write tests for task ACs (RED)
            Agent->>Agent: Verify tests fail
            Agent->>Agent: freeze-tests --spec SPEC-XXX (Lock test & spec checksums)
            Agent->>Git: git commit -m "test(SPEC-XXX): ..." -- tests/
            loop Implementation Loop
                Agent->>Code: Implement production code (GREEN)
                Agent->>Agent: check-tests (test & spec immutability check)
            end
        end

        Agent->>Tests: Run full test suite, check-tests & validate --check-tests
        Agent->>Specs: close --id SPEC-XXX
        Agent->>Git: git commit -m "feat(SPEC-XXX): ... Closes: SPEC-XXX" (1 single closing commit)
        Agent->>User: Spec completed and committed!
    end
```
