# API L2 Finding-Code Coverage Decision

Date: 2026-12-23

Status: `AI 已审定并实现方案 A；真实资格材料待验证`

## Scope

This decision concerns qualification coverage for the ten registered finding
codes in [API L2 taxonomy v1](../evaluation/api-l2-finding-taxonomy-v1.md).
It does not redefine taxonomy meanings, severity labels, anchors, clean cases,
or the user's existing API Pool grants. The user directed that AI adjudicate
the taxonomy, labels, thresholds, and quality. The recommendation below is an
AI assessment, not a claim that held-out qualification has passed.

## Verified Current State

- The checkout is on `codex/translation-workflow-audit-20261117` at
  `d418ec745130e46c523dcc2f94b546b071ba5c3e`. It already contains a broad,
  mixed set of tracked and untracked changes; this investigation preserves it.
- Taxonomy v1 defines ten finding codes. The current development packet has
  positive findings for eight; `continuity.context_conflict` and
  `format.structure_mismatch` have no positive development examples.
- The development reviewer request uses source/candidate case material.
  Taxonomy documentation notes that these two code types need approved story
  facts or explicit formatting rules to ground adjudication.
- Qualification packet v3 has packet-bound review context that can carry
  `story_facts` and `format_rules`, and reviewer requests include that context.
  This proves the contract can carry those inputs; it does not prove the API
  generator can produce valid examples, that blind adjudication will be
  reliable, or that a reviewer can detect them.
- `api_l2_held_out._score_units()` requires clean units and at least one unit
  for each severity. It aggregates eligible/detected independent units by
  severity and requires every gold finding of that severity within a unit to
  be detected. It does not require every taxonomy code to appear and does not
  produce per-code recall.
- The route qualification report applies exact-binomial bounds to the three
  severity strata and clean-unit false positives. Its schema has no per-code
  counts or per-code thresholds. Existing zero-error planning references are
  59 severe, 29 major, 9 minor, and 59 clean independent units; severity
  strata may overlap and these values are not a summed packet size.
- The latest documented local regression is 370 synthetic/loopback tests
  passed. That verifies local contracts and recovery behavior only; it is not
  evidence of per-code API quality or route qualification.
- No API request, credential read, or upstream investigation was performed for
  this decision record. Existing API-only and fail-closed production
  boundaries remain unchanged.

## Options

### A. Require Structural Coverage; Report Per-Code Metrics Descriptively

Require every taxonomy v1 code to appear in at least one independently
adjudicated held-out unit. Report per-code eligible-unit counts,
detected-unit counts, and descriptive recall, while keeping inferential
pass/fail thresholds at the existing severity and clean-unit levels.

- Advantages: Makes missing code coverage explicit; fits the current
  severity-level qualification design; avoids treating tiny per-code samples
  as statistically conclusive; and avoids adding ten new inferential gates.
- Disadvantages: Presence of one example proves coverage only, not reliable
  detection for that code. Descriptive rates can be noisy and must not be
  presented as code-level qualification.
- Appropriate when: The claim should cover every taxonomy category
  structurally, while the sample budget supports severity-level inference but
  not robust inference for every code.

### B. Add an Inferential Gate for Every Finding Code

Require every code to meet a pre-registered per-code recall confidence bound,
with a defined independent-unit denominator, code-specific target threshold,
and sample plan. Keep the existing severity and clean gates as separate
requirements.

- Advantages: Supports a more granular claim about each code and makes weak
  code performance a qualification failure instead of a descriptive warning.
- Disadvantages: Requires explicit per-code thresholds and enough independent
  examples for each code; rare or context-dependent codes may dominate sample
  cost. The overall claim and treatment of ten simultaneous code-level
  conclusions must be specified before opening the held-out key. It requires
  versioned config/report contracts plus new generation, scoring, rejection,
  and recovery tests.
- Appropriate when: Production use requires evidence that the fixed route
  meets a minimum detection standard for each individual taxonomy code and
  sufficient independent material can be prepared.

### C. Keep the Existing Severity-Only Qualification

Leave sample plan, scorer, report, and claim at severity/clean strata without
requiring code presence.

- Advantages: No schema migration or sample-plan expansion; retains the
  current statistical contract.
- Disadvantages: A route could satisfy the current report while never seeing
  one or more taxonomy codes. The qualification claim must remain explicitly
  severity-level and cannot imply all-code coverage.
- Appropriate when: The intended qualification scope is deliberately limited
  to severity-level performance, and code-level coverage is not needed for
  the intended use.

## AI Adjudication

Select **A** for the next qualification-contract revision. It closes the
current blind spot without pretending that a single example per code can
establish code-specific statistical performance. Treat missing coverage as a
fail-closed qualification-plan defect; treat per-code recall as descriptive
only. Keep B available as a later, separately versioned expansion if route
qualification is intended to make code-specific performance claims.

Implementation applies this policy to versioned local contracts; it does not
make a route qualification claim. The user directed AI to adjudicate taxonomy,
labels, thresholds, and quality.

## Implemented Contract and Remaining Verification

Implemented:

1. Bind the selected coverage policy and exact taxonomy-v1 code set into a new
   versioned qualification config/report contract.
2. Require at least one positive, independently adjudicated unit for every
   code before scoring can qualify; preserve unit clustering and reject
   missing, unknown, or duplicate coverage declarations.
3. Report each code's eligible independent-unit count, detected-unit count,
   and descriptive recall without presenting it as an inferential gate.
4. Add tests for all-code coverage, missing-code rejection, overlapping
   findings within a unit, code-level counts, tampering/drift, and one-shot
   recovery. Verify existing severity/clean exact-bound behavior remains
   unchanged.
5. Keep one-shot consumption and recovery bound to the new config/evaluation
   digest; existing consumed intents are never replayed.

Local synthetic contract tests pass; this does not verify real API generation,
adjudication, reviewer quality, independent held-out material, or route
qualification. Any new API batch requires fresh explicit authorization and
fresh packet, output directory, and one-shot intents. Existing consumed
intents are never replayed.

## Boundaries

- No source code, test contract, threshold, evaluation config, or production
  gate was changed by this investigation.
- No API request or local AI inference was run.
- Existing API Pool grants remain the only outbound authorization basis.
- Production content, reviewer, qualification, and publication gates remain
  fail-closed.
- No conclusion is made about relay internals, upstream providers, or billing.
