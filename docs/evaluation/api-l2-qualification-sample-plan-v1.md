# API L2 Qualification Sample Plan v1

Date: 2026-12-23

Status: `AI 规划；本地 qualification config v3 已严格校验并冻结；新批次 held-out 材料与 route qualification 未完成`

## Purpose and Boundaries

This plan applies the current API L2 taxonomy v1, config v3, and one-sided
exact-binomial qualification rules to independent story-premise clusters.
It does not authorize a new API batch, assert that held-out materials exist,
or claim that any route qualifies. Any API-generated batch needs separate
explicit authorization and fresh packet, output directory, and one-shot
intents.

Only API calls are in scope; no local AI inference. Existing API Pool grants
remain the authorization basis. AI adjudicates generated material, taxonomy
codes, finding labels, severity, and quality. A generated target is not gold:
the blind adjudicated key determines actual eligibility and scorer counts.

## Unit and Zero-Error Planning References

One unit is one independently generated story premise cluster. Multiple cases
or chapters from the same story remain one unit. Held-out units must not reuse
development premises or split a story into multiple independent samples.

| Stratum | Zero-error planning reference | Counting condition |
| --- | ---: | --- |
| Severe positive | 59 | At least one AI-adjudicated severe finding |
| Major positive | 29 | At least one AI-adjudicated major finding |
| Minor positive | 9 | At least one AI-adjudicated minor finding |
| Clean | 59 | No AI-adjudicated finding |
| **Unique story-unit planning range** | **118-156** | Depends on positive severity-stratum overlap |

The positive strata provide 97 stratum memberships. The unique-unit lower
bound is 118: 59 severe-positive units plus 59 distinct clean units, with all
29 major and 9 minor units overlapping severe units. The upper planning value
is 156 if all three positive severity strata are disjoint. These are bounds,
not a promise that API-generated and AI-adjudicated material will realize the
overlap. Every severity bound is computed from independent units eligible for
that severity; clean units cannot also be positive units. Cross-severity
overlap is permitted, but one story can never become multiple independent
units. All ten taxonomy codes must occur in at least one independently
adjudicated positive unit. Code coverage may overlap severity strata and adds
no separate units when the required code is already present; it adds no
per-code inferential pass threshold. A unit with multiple gold findings at
one severity or code counts once for that stratum, and the scorer requires all
such findings in that unit to be detected for a detected-unit count.

The 59/29/9/59 values are zero-error planning references for the existing
one-sided 95% exact-binomial bounds, not unconditional minima or guarantees
of qualification. Any
miss, false positive, abstention, missing result, or mapped-verdict mismatch
can prevent qualification; the report must recompute bounds from actual
independent-unit counts. The taxonomy has ten codes; per-code recall remains
descriptive under coverage decision A.

## Minimum-Overlap Allocation Template

The following symbolic allocation reaches the 118-unit lower planning bound.
These are planning slots, not generated stories, labels, API targets, or
qualification evidence.

| Symbolic units | Planned membership | Unique units |
| --- | --- | ---: |
| `P001`-`P059` | Severe-positive stratum | 59 |
| `P001`-`P029` | Also major-positive; only if the same unit has an independently supported major finding | 0 additional |
| `P030`-`P038` | Also minor-positive; only if the same unit has an independently supported minor finding | 0 additional |
| `C001`-`C059` | Clean stratum; distinct from every positive unit | 59 |
| **Total** | 59 severe + 29 major + 9 minor + 59 clean memberships | **118** |

For code coverage, reserve at least one positive-unit slot for each taxonomy
code across `P001`-`P059`; a slot counts only when the blind AI adjudicator
confirms the code from source/candidate evidence. Do not add unrelated defects
to a story or force a code/severity label merely to satisfy this template.
Spreading code slots across more positive units does not change the 118-unit
minimum unless it requires a new independent story. More conservative
allocations may use up to 156 unique units when severe, major, and minor
positive strata do not overlap.

## Request-Count Planning (Not Pricing)

The current runner sends one generation request per unit, one whole-packet
independence-audit request, one adjudication request per unit, and one reviewer
request per case. For a fresh single pass with no retries:

```text
logical API requests = 2 * unit_count + case_count + 1
case_count >= unit_count
```

The 118-unit template therefore has a lower bound of 355 logical requests if
it uses exactly one case per unit. The 156-unit disjoint-positive upper plan
has a lower bound of 469 requests under the same one-case assumption. Additional
cases add one reviewer request each. These values are source-derived request
counts, not usage or cost estimates; prompt/output token totals, route tokenizer
accuracy, and the active relay/account tariff are not established by this
plan. No request is authorized by this arithmetic.

## Assignment Contract v1

The qualification assignment is reconstructed from existing versioned
artifacts; do not create a second editable source of truth:

| Contract field | Authoritative artifact and validation |
| --- | --- |
| Unit and premise lineage | Packet `unit_definition` plus each generation-manifest row's `unit_id`, `premise`, `generation_request_sha256`, and sorted `case_ids`. The canonical duplicate key is SHA-256 of UTF-8 `NFKC`-normalized premise after Unicode whitespace collapse and `casefold()`. It detects canonical text duplicates only; it does not establish semantic independence. |
| Case assignment | Each manifest unit's sorted `case_ids` must exactly match packet cases assigned to that `unit_id`; packet and manifest digests bind the content. A story's chapters/cases stay under one unit. |
| Planned code/severity slots | The per-case `case_targets` exist only in generation requests and are bound by request digest. They are instructions, never packet labels or gold. |
| Context evidence slots | For context-dependent targets, the generated case must populate the code's required version-bound context field: continuity=`story_facts`, format=`format_rules`, terminology=`glossary`, character voice=`character_voice_guides`, narrative voice=`narrative_style_guides`. The packet digest binds actual context. Other codes rely on source/candidate evidence; unsupported addition may use `story_facts` when needed. |
| Independence decision | The whole-packet AI audit binds the packet digest and exact unit IDs. It must return `independent=true` and no duplicate groups. This is an AI audit receipt, not mathematical proof. |
| Actual finding evidence and strata | The API-blind adjudicated key binds packet digest and per-unit adjudicator requests. Only its findings, severity, case anchors, stage verdicts, and publication checks are gold. The scorer groups by packet `unit_id` and recomputes severity/code eligibility, clean units, overlap, and detection from this key plus locked reviewer results. |

This contract has two explicit stages. Before sending, generation preflight
rejects duplicate unit/case IDs, canonical duplicate premises, invalid
code/severity slots, missing target-required context after generation, and
underfilled planned strata. After generation, strict packet validation checks
manifest-to-case coverage and digests; the whole-packet AI audit checks
cross-unit independence. After blind adjudication, the scorer recomputes
actual overlap from gold labels. A planned target, a unique hash, or a
different `unit_id` never proves an independent story or an eligible gold
finding.

The offline `summarize_held_out_assignments(packet, key)` helper is a
non-authoritative structural audit of the validated packet/key join. It reports
lineage, actual key findings, context-field presence, and recomputed overlap;
it does not read reviewer results, consume generation targets, issue a
qualification decision/receipt, or authorize production. The one-shot scorer
remains the only component that evaluates locked reviewer results against the
frozen qualification bounds.

The symbolic template is not actual material or a final adjudicated
allocation. Any unsupported or differently adjudicated target changes actual
eligibility and may leave the plan underfilled.

## Finding-Code Evidence Matrix

Each positive target must be grounded in the source/candidate pair. Add
version-bound context only where the finding depends on a project-approved
fact or rule. The target guides generation; the blind adjudicator decides
whether the resulting defect is actually supported.

| Finding code | Minimum evidence in its case | Context field to populate when used |
| --- | --- | --- |
| `fidelity.semantic_shift` | Source meaning, polarity, fact, or reference is clear; candidate materially changes it. | None required |
| `completeness.omission` | Meaning-bearing source content is absent from the candidate and not preserved elsewhere in the case. | None required |
| `completeness.unsupported_addition` | Candidate adds a material factual claim not supported by source or approved context. | `story_facts` when approved facts are needed to establish the boundary |
| `terminology.inconsistent_or_wrong` | A required canonical name or term is supplied and the candidate violates it. | `glossary` |
| `fluency.language_error` | Chinese grammar/phrasing materially impairs comprehension, not merely style preference. | None required |
| `style.character_voice_mismatch` | Source-supported characterization or an approved voice constraint is concrete and materially violated. | `character_voice_guides` when guide-dependent |
| `style.narrative_voice_mismatch` | Source-supported register or an approved narration constraint is concrete and materially violated. | `narrative_style_guides` when guide-dependent |
| `continuity.context_conflict` | A specific, approved story fact is included and the candidate contradicts it. | `story_facts` |
| `format.structure_mismatch` | A specific project formatting rule is included and the candidate materially violates it. | `format_rules` |
| `fidelity.ruby_reading_loss` | Source establishes that the reading affects identity, meaning, wordplay, or canonical naming; candidate loses that information. | `glossary` or `story_facts` when the evidence is not self-contained in the source |

`api_l2_held_out_runner.py` currently requires target context for continuity,
format, terminology, character voice, and narrative voice cases. The packet
validator binds all declared context into the generated packet digest and
review requests. Do not add context merely as decoration: it must be
version-bound evidence relevant to the target.

## Generation and Blind Evaluation

1. Freeze a route-bound config v3 with the selected sample minima, taxonomy
   and review-policy digests, stage routes/contracts, and parameters.
2. Generate fresh held-out story clusters through the existing API Pool route.
   Keep generation targets out of the packet labels, independence audit, and
   blind adjudicator payload.
3. Run one whole-packet independence audit. Reject duplicate, dependent, or
   malformed unit evidence; do not split or relabel a story to inflate counts.
4. Build the key with the adjudicator blind to reviewer results and generation
   targets. Verify all ten code minima and severity/clean unit minima against
   the adjudicated key. Record the actual unique-unit total and overlap matrix;
   do not assume the lower-bound allocation was achieved.
5. Run the reviewer on its separately bound API Pool route. Lock the complete
   result set before one-shot scoring. Any consumed intent is never replayed.
6. Accept a route claim only if exact bounds, zero-error requirements, all
   code coverage, route/config/policy/taxonomy digests, and artifact bindings
   all validate.

## Verification and Remaining Gates

- `2026-12-24 frozen config` The create-only, ignored local artifact
  `scratch/api-l2/api-l2-qualification-config-v1-20261224.json` declares
  `translatorai.api-l2-evaluation-config.v3`, binds all four API stages,
  the current profile digest, taxonomy/policy digests, 59/29/9/59 unit
  minima, and one positive unit for each of ten finding codes. Its canonical
  SHA-256 is
  `399ec9a6c5588588bee2886bf0c611aac0a18140f7d197340971967fe6190cff`.
  The builder used the credential-free profile loader; no key was loaded.
  The configuration is frozen to this local profile digest and route
  assignment; changing the profile, route, prompt, policy, taxonomy,
  parameters, or sample plan requires a new config and new evaluation batch.
  `scripts/run_api_l2_calibration.py --config ...` returned
  `status=validated_only` and `send_required=true`. No API request was made.
- Local proxy TCP CONNECT and TLS 1.2 handshakes to the two configured HTTPS
  origins succeeded on 2026-12-24. These checks sent no HTTP/API request and
  establish only local proxy/transport connectivity.
- The saved profile is schema v14 while current code supports v15. JYQF
  tokenizer metadata is approximate; JOJO tokenizer metadata is unknown.
  Actual model identity, account capability, API protocol behavior, and
  quality remain unverified. The local route/config binding is frozen, but
  these unknowns must be reported as qualification limitations; no claim of
  route qualification or production eligibility follows.
- `已验证（2026-12-24 offline）` Strict `_validate_config()` on the frozen
  config confirms severity minima `severe=59`, `major=29`, `minor=9`,
  `clean=59`, plus all ten taxonomy v1 codes at one positive unit each.
  The positive strata may overlap, so the unique-unit planning range remains
  118-156; code coverage adds no units when those codes are adjudicated within
  already eligible positive units. This validates configuration only, not
  generated materials or actual gold coverage.
- `已验证（2026-12-24 runner call granularity）` The source runner performs
  one generation call per unit, one whole-packet independence audit, one blind
  adjudication call per unit, and one reviewer call per case. The single-pass
  logical request count is `2U + C + 1`, where `C >= U`; with exactly one case
  per unit, the planning bounds are 355 requests at 118 units and 469 at 156.
  This is not token usage or a price estimate; prompt/output sizes, tokenizer
  accuracy, retries, and applicable relay/account tariff remain unknown. The
  arithmetic authorizes no API call.
- Scorer tests must prove that missing strata or code coverage fail closed,
  multiple findings in one unit count once, and a missed finding prevents that
  unit from counting as detected.
- Report/receipt tests must preserve the existing exact-binomial thresholds,
  validate all ten descriptive code counts/recalls, and reject digest or count
  drift.
- The current-profile snapshot is strict-schema validated and frozen as the
  input config for the next qualification batch. It does not prove API
  quality, independent material, reviewer completeness, qualification, or
  production eligibility.
- The frozen artifact records the configured routes, prompts, parameters,
  grant categories, policy/taxonomy digests, sample minima, and qualification
  rules. Profile schema/capability metadata and tokenizer applicability remain
  limited or unknown; the config digest does not certify provider behavior.
- Still incomplete: generation of at least 118 independent story clusters
  (up to 156 under disjoint positive strata), whole-set
  independence audit, blind adjudicated key, complete reviewer results,
  one-shot qualification, production workflow issuer, bundle-bound reviewed
  full-book Knowledge, real translation, and AI/reader/EPUB acceptance.

See [finding-code coverage decision](../decisions/2026-12-23-api-l2-finding-code-coverage.md),
[taxonomy v1](api-l2-finding-taxonomy-v1.md), and
[development verification](../development.md).
