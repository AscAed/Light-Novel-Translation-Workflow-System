# Gemini Decision 1 / Embedding 2 Evaluation Preregistration

Use one copy per experiment. Keep this file outside Git when it contains
private work identifiers, reviewer assignments, rights evidence locations, or
operational details. Do not put source text, translations, API keys, profile
contents, or private endpoint URLs in this record.

This is a planning template, not authorization or a quality result. Do not
send project content until all applicable gates below have named owners and
recorded approval. Do not inspect held-out results until the freeze section is
complete.

The user's previously confirmed pilot-work rights remain scoped to that
specific pilot. They do not by themselves establish permission for a
particular Google endpoint/project, data tier, payload category, professional
reviewer, retention period, or publication purpose.

## 1. Record

- Experiment ID (opaque):
- Preregistration revision:
- Created at (UTC):
- Status: `计划` / `已验证` / `已废弃`
- Experiment owner:
- Data owner:
- Quality lead:
- Independent adjudicator:
- Private evidence directory (outside the repository):
- Code checkout and commit:
- Runtime OS and Python:
- Relevant dependency lock/version evidence:

## 2. Claim and Scope

Select exactly one primary claim:

- [ ] Candidate-pool ranking only. No claim about full-corpus recall or
  generated translation quality.
- [ ] End-to-end translation quality. Requires the paired blind translation
  protocol in section 8 in addition to ranking evidence.
- [ ] Other, specify:

Primary question:

In-scope workflow and user decision:

Explicitly out of scope:

Do not treat synthetic tests, SDK loopback, provider self-evaluation, a
successful API probe, or a candidate-pool metric as proof of project
translation quality.

## 3. Rights, Recipient, and Data Gates

Complete one row per source/work, processing purpose, and recipient. Keep
supporting evidence in the private evidence directory; record only its opaque
reference here.

| Data/source ID | Version/hash reference | Intended purpose | Recipient/provider/project reference | Data categories | Allowed processing and retention | Evidence reference | Owner approval and date |
| --- | --- | --- | --- | --- | --- | --- | --- |
| | | | | | | | |

- [ ] Rights and platform terms reviewed for local processing.
- [ ] Rights and terms reviewed for the exact external recipient and purpose.
- [ ] Human review, storage, deletion, and any reporting/publication uses
  separately covered.
- [ ] Provider account/project data tier verified by its owner.
- [ ] Runtime grants cover every payload category; unknown origin/tier is not
  treated as approval.
- [ ] No private source text, translation, credentials, or endpoint secrets are
  included in committed artifacts or logs.

If any applicable item is incomplete, do not send data. Record the blocker and
continue only with authorized synthetic material.

## 4. Dataset and Split Freeze

- Dataset ID (opaque):
- Source/version evidence reference:
- Baseline reviewed TM index ID and SHA-256:
- Candidate reviewed TM index ID and SHA-256:
- Baseline Embedding provider/model/protocol/task/dimensions:
- Candidate Embedding provider/model/protocol/task/dimensions:
- Decision provider/model/protocol:
- Query and candidate construction rule:
- Candidate pool limits and coverage rule:
- Chapter/grouping policy ID:
- Development query/group counts and rationale:
- Held-out query/group counts and rationale:
- Excluded examples and predeclared reasons:
- Leakage review owner and evidence reference:
- Held-out custodian (must not tune on held-out):

Rules:

- Keep every query and its chapter/group in exactly one split.
- If whole-book knowledge from a work was used, do not describe unseen chapters
  from that work as unseen-work generalization.
- Keep query text, source/translation pairs, and rights evidence in the
  controlled local dataset, not in this record.
- Freeze the split manifest and input hashes before model calls or tuning.

## 5. Human Labels and Blinding

- Label protocol ID and version:
- Rubric version:
- Reviewer A role/qualification reference:
- Reviewer B role/qualification reference:
- Adjudicator role/qualification reference:
- Independent labeling procedure and evidence reference:
- Disagreement and abstention procedure:
- Label coverage target:
- Blinding and randomization procedure:
- Conflict-of-interest declaration:

Required label dimensions for TM ranking:

- [ ] Relevance
- [ ] Translation faithfulness
- [ ] Usable = relevant AND translation-faithful
- [ ] Human reusability score 0-4, if Score is evaluated

Reviewer labels and receipts are declarations; they do not authenticate
identity, independence, or adjudication. Record missing, disputed, and
unreviewed examples; do not silently drop them.

## 6. Frozen Systems and Arms

Record exact configuration references or hashes. Never paste secrets.

| Arm | Embedding/index identity | Ranking method | Decision policy/model | Fallback and abstention behavior | Generation settings, if applicable |
| --- | --- | --- | --- | --- | --- |
| Baseline | | Cosine | | | |
| Candidate A | | Noul | | | |
| Candidate B | | Choice with explicit none-usable option | | | |
| Candidate C | | Score with fixed 0-4 rubric | | | |

- Prompt/template version and private hash reference:
- Noul thresholds and policy ID:
- Choice gate, margin, and policy ID:
- Score rubric, minimum-useful score, margin, and policy ID:
- Candidate count and order rules:
- Temperature/seed or provider defaults:
- Timeout/retry policy:
- SDK and adapter versions:
- Configuration freeze timestamp (UTC):

Do not infer equivalent controls across providers. Record an unavailable
setting as unknown rather than inventing a value.

## 7. Outcomes and Predeclared Gates

Fill numeric thresholds, units, direction, population, and missing-data policy
before the held-out freeze. Empty thresholds mean exploratory analysis only.

| Outcome | Primary/secondary | Split | Metric and unit | Acceptance threshold and direction | Missing-data rule | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| Usable ranking | | development / held-out | | | | |
| Harmful top-1 changes | | development / held-out | | | | |
| Coverage/abstention/fallback | | development / held-out | | | | |
| Relevance and faithfulness | | development / held-out | | | | |
| Score calibration, if applicable | | development / held-out | | | | |
| Paired latency | | development / held-out | | | | |
| Requests and token coverage | | development / held-out | | | | |
| External reported cost | | development / held-out | | | | |
| Translation quality, if claimed | | development / held-out | | | | |

- Chapter-cluster interval method, resamples, and seed:
- Minimum number of independent groups:
- Sample-size rationale and uncertainty limits:
- Severe-error rule for translation claims:
- Multiple-comparison policy:
- Decision rule when an interval crosses the threshold:
- Rule when the result is underpowered or labels are disputed:

Do not derive a monetary amount from token counts. Record the external billing
source, currency, observation period, and reconciliation owner.

## 8. Paired Translation Protocol (Required for Translation Claims)

- Same source/query and reviewed TM snapshot:
- Baseline retrieval order:
- Candidate retrieval order:
- Generation model/provider/protocol and exact configuration:
- Prompt, glossary, summary, and context hashes:
- Generation randomness controls:
- Output version/hash custody:
- Anonymous presentation and randomized order:
- Independent bilingual reviewers:
- Separate reader-experience reviewers, if used:
- Adjudication process:
- MQM/severity rubric version:
- Critical dimensions and reporting denominators:
- Exclusions and missing-output treatment:

Reviewers must not see which retrieval/model arm produced each output. A
Decision model's own answer is not a gold label. Zero severe errors is a
necessary condition for a passing sample, not proof of error-free translation.

## 9. Budget, Runtime, and Stop Conditions

- Maximum provider requests by service and split:
- Maximum input/output tokens, if enforceable:
- Maximum authorized spend and currency:
- Budget owner and verification method:
- Allowed execution window:
- Concurrency:
- Expected local CPU/memory/storage:
- Stop/abort operator:

Stop before sending if rights, recipient, grant, model identity, split, or
budget cannot be verified. Stop on content blocking, unexpected recipient,
schema drift, or budget breach. Treat an unknown send outcome as unresolved;
do not retry until reconciled under the existing recovery procedure.

## 10. Freeze and Execution Log

Before held-out access, freeze and hash:

- [ ] Dataset/split manifest and labels.
- [ ] Baseline/candidate index identities and exact bytes.
- [ ] Model, prompt, policy, thresholds, and generation settings.
- [ ] Primary outcomes, acceptance gates, uncertainty, and missing-data rules.
- [ ] Rights, recipient, tier, grants, reviewer, and budget evidence references.
- [ ] Development report and decision to proceed, signed by the owners above.

| Run ID | UTC time | Split | Input/config hashes | Operator | Requests | Tokens | Report reference | Status and deviations |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| | | | | | | | | |

Run held-out once after the freeze. Preserve the original report and any
failure record; do not overwrite or silently rerun an unknown or failed
artifact.

## 11. Decision and Rollback

- Acceptance result against each predeclared gate:
- Deviations and unresolved findings:
- Quality lead decision and date:
- Data owner decision and date:
- Operational owner decision and date:
- Production change separately authorized? yes / no
- Rollback owner and tested command:
- Baseline snapshot and cosine fallback retained at:
- Follow-up defect/issue references:

No evaluation result automatically changes a production route, Decision
threshold, API grant, embedding identity, or reviewed TM snapshot.
