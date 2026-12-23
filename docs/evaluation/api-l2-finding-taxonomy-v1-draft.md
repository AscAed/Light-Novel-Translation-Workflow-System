# API L2 Finding Taxonomy v1 Draft (Superseded)

Status: `已废弃` — this proposal was superseded on 2026-12-10 by the
[AI-adjudicated API L2 finding taxonomy v1](api-l2-finding-taxonomy-v1.md).
The remaining text is a historical record of the pre-adjudication proposal;
its statements about the evaluator, schemas, labels, and pending decisions do
not describe the current implementation.

This draft follows the selected versioned-taxonomy direction. It does not define
approved labels, qualify a reviewer, authorize a Provider request, or change the
production review/publication gates.

## Evidence and Scope

- The current API L2 development evaluator accepts five provisional dimensions:
  `semantic_fidelity`, `omission`, `title`, `paragraphs`, and `ruby`.
- The current mapping reaches only `stage:fidelity` and `check:format`.
- The production reviewer contract declares stages `fidelity`, `fluency`, and
  `style`, plus checks `fidelity`, `completeness`, `terminology`,
  `character_voice`, `continuity`, `readability`, `format`, and
  `sensitive_content`.
- The project evaluation plan defines severe errors as key meaning/fact/
  relationship errors, major errors as those impairing understanding,
  characterization, important terminology, or readability, and minor errors
  as local defects that do not change key meaning. These are initial working
  definitions, not approved API L2 thresholds.
- No development labels have been independently verified. Existing fixtures
  are too small and do not cover the full reviewer contract.

## Proposed Contract

Proposed identifier: `translatorai.api-l2-finding-taxonomy.v1`.

Every finding would carry a stable `code`, an instance-level `severity`, and a
source or candidate anchor. `severity` describes impact for that occurrence;
it is not permanently assigned by the code. Stage/check targets support
coverage reporting and must not be treated as gold verdicts unless separately
labelled.

The current result schema uses `dimension`, not `code`. Adopting this proposal
therefore requires an explicitly versioned result-schema change. Do not silently
reinterpret existing development keys or results.

## Candidate Codes and Coverage

All rows below are proposals for review. Mappings indicate where a reviewer
should assess the issue; they do not assert that the current evaluator can
detect or correctly classify it.

| Proposed code | Candidate meaning | Existing seed relationship | Proposed review targets |
| --- | --- | --- | --- |
| `fidelity.semantic_shift` | Source meaning, polarity, fact, reference, or relation is changed in the candidate. | `semantic_fidelity`, `title` | `stage:fidelity`, `check:fidelity` |
| `completeness.omission` | Source meaning-bearing content is absent from the candidate. | `omission` | `stage:fidelity`, `check:completeness` |
| `completeness.unsupported_addition` | Candidate adds a material claim not supported by source or approved context. | No direct seed | `stage:fidelity`, `check:completeness` |
| `terminology.inconsistent_or_wrong` | A required term, name, or approved glossary entry is wrong or inconsistently rendered. | No direct seed | `stage:fidelity`, `check:terminology` |
| `fluency.language_error` | Chinese grammar or phrasing materially impedes comprehension. | No direct seed | `stage:fluency`, `check:readability` |
| `style.voice_mismatch` | Register, narrator voice, or character voice materially departs from supported context. | No direct seed | `stage:style`, `check:character_voice` |
| `continuity.context_conflict` | Candidate conflicts with established source context or approved book knowledge. | No direct seed | `stage:fidelity`, `check:continuity` |
| `format.structure_mismatch` | Paragraph structure, ordering, or required layout is lost or corrupted. | `paragraphs` | `check:format` |
| `format.ruby_error` | Ruby content or its reading association is lost, wrong, or attached incorrectly. | `ruby` | `check:format` |
| `sensitive_content.policy_issue` | Candidate or source handling appears to conflict with an explicitly supplied content policy. | No direct seed | `check:sensitive_content` |

`title` is provisionally treated as a location/anchor for semantic or
completeness findings, not as a standalone defect class. The evaluator currently
supports title anchors, but a title-specific code should be added only if
independent reviewers establish a distinct, non-overlapping rule.

The `sensitive_content.policy_issue` proposal requires a separately approved
policy reference and reviewer instruction. It must not be used to infer policy
from content or to replace the system's fail-closed send gate.

## Severity Proposal

Use the existing evaluation-plan definitions as starting anchors:

| Severity | Proposed impact rule | Current evidence boundary |
| --- | --- | --- |
| `severe` | Reverses or omits a key fact, causal relation, critical reference, or otherwise makes a material passage convey a substantially wrong meaning. | No verified severe development seed currently exists; recall must remain `null` until labelled cases exist. |
| `major` | Materially impairs understanding, characterization, an important term, continuity, or readability without reaching severe impact. | Existing definitions are preliminary; boundary cases need independent adjudication. |
| `minor` | Local grammar, format, or tone defect that does not change key meaning or materially impair understanding. | Must distinguish actual defects from acceptable translation variation. |

Severity is assigned per finding, not inferred from its code. A single issue
must not be double-counted merely because it affects multiple review targets.
Where reviewers disagree on code, severity, or anchor, preserve the disagreement
for adjudication rather than silently selecting the higher score.

## Versioning and Compatibility Proposal

- Freeze the code meanings, target mappings, severity anchors, and boundary
  examples together under the taxonomy identifier.
- Adding a code without changing existing meanings may be a compatible minor
  taxonomy revision only after the evaluator and dataset declare that revision.
- Changing a code's meaning, severity rule, or target mapping requires a new
  incompatible version and relabelling or explicit migration of affected data.
- Retired codes remain readable and are marked deprecated; never recycle a code
  for a different meaning.
- Bind each result, answer key, report, and preregistration to the taxonomy ID
  and digest before scoring.
- Until an approved version is implemented, keep the current development
  schema, fixtures, and report explicitly provisional and
  `qualification_claim_allowed: false`.

## Review and Acceptance Gates

Before implementation adopts this taxonomy:

1. A bilingual quality owner approves each code definition, inclusion and
   exclusion examples, severity boundaries, overlap handling, and stage/check
   targets.
2. Independent bilingual reviewers label development cases without seeing
   model outputs; disagreements are adjudicated and retained.
3. Development data covers every adopted code and severity needed for a
   proposed metric. Missing severe examples remain an explicit gap.
4. The result schema, request rubric, scorer, fixtures, and report bind the same
   taxonomy ID and reject mismatches.
5. Tests prove old provisional keys cannot be silently interpreted as the new
   taxonomy and unknown/deprecated codes follow the approved compatibility
   rule.
6. Qualification thresholds are preregistered on development data before any
   independently held-out evaluation.
7. Held-out labels are independently verified and kept outside the reviewer
   request path. The current repository-visible answer key is not acceptable
   for confirmatory held-out scoring.

External route/account reconciliation and data-processing authorization remain
separate prerequisites. Passing these taxonomy gates would not authorize an API
call or change production gates.
