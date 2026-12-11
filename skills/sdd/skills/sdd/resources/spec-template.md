---
id: SPEC-XXX
title: "Specification Title"
status: draft # Options: draft | approved | completed | superseded | rejected
depends_on: []
supersedes: null
refs: []
created_at: YYYY-MM-DD
completed_at: null
test_files: []
---

# SPEC-XXX: Specification Title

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
