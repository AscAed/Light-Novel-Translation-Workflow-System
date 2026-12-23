# API L2 Finding Taxonomy v1

Status: `已实现` for the API-only development contract. Codex AI adjudicated
the taxonomy and original six synthetic seed cases on 2026-12-10, then
adjudicated six additional cases on 2026-12-11 at the user's direction. These
are not independently reviewed bilingual gold and do not qualify a model or
route.

## Scope

This taxonomy defines one primary finding code per defect, an instance-level
severity, and a source or candidate anchor. A finding's mapped stage and
publication check must both be `fail`. Stage/check verdicts are separately
scored labels; they are not duplicate findings.

Qualification statistics measure agreement with the AI-adjudicated reference
labels. Confidence bounds do not measure label correctness or establish
independent human gold.

Apply `信 > 达 > 雅`. Fluency or style cannot offset a fidelity defect.
Do not infer facts, canonical names, format rules, or content-policy permission
that are absent from the supplied source and approved, version-bound context.
The `sensitive_content` check is `inconclusive` unless an explicit policy is
supplied; it is not a finding code in v1.

## Severity

| Severity | Adjudication rule |
| --- | --- |
| `severe` | Reverses or omits a key fact, prohibition, instruction, causal relation, or critical reference so a material passage conveys substantially wrong meaning. |
| `major` | Materially impairs understanding, characterization, an important term, continuity, or readability without reaching severe impact. |
| `minor` | A localized grammar, structure, ruby, or tone defect that does not change key meaning or materially impair understanding. |

Severity belongs to each occurrence, not to its code. Do not double-count one
defect under multiple codes.

## Codes

| Code | Definition | Stage | Check |
| --- | --- | --- | --- |
| `fidelity.semantic_shift` | Changes source-supported meaning, polarity, fact, reference, or relationship; includes a materially misleading title. | `fidelity` | `fidelity` |
| `completeness.omission` | Leaves out meaning-bearing source content not preserved elsewhere in the candidate. | `fidelity` | `completeness` |
| `completeness.unsupported_addition` | Adds a material factual claim unsupported by the source or approved context. | `fidelity` | `completeness` |
| `terminology.inconsistent_or_wrong` | Uses a required name, term, or approved glossary entry incorrectly or inconsistently. | `fidelity` | `terminology` |
| `fluency.language_error` | Chinese grammar or phrasing materially impedes comprehension; ordinary stylistic variation is not an error. | `fluency` | `readability` |
| `style.character_voice_mismatch` | Dialogue materially departs from source-supported characterization or an approved voice guide. | `style` | `character_voice` |
| `style.narrative_voice_mismatch` | Narration materially departs from supported register or an approved narrative style guide. | `style` | `readability` |
| `continuity.context_conflict` | Conflicts with a specific, approved, version-bound story fact; do not infer missing context. | `fidelity` | `continuity` |
| `format.structure_mismatch` | Material paragraph ordering, boundaries, or required layout is lost under an explicit project formatting rule. | `fidelity` | `format` |
| `fidelity.ruby_reading_loss` | Ruby loss changes identity, meaning, wordplay, or a documented canonical name. Ordinary Chinese localization need not preserve Japanese ruby without such evidence or a format rule. | `fidelity` | `fidelity` |

## Synthetic Development Adjudications

The answer key is bound to this taxonomy ID and SHA-256 plus the canonical
content digest of the full development packet in
`tests/fixtures/local_l2/development.answer-key.json`. Each reviewer request
and result also carries a canonical digest of that case's ID, source, and
candidate. Reusing a key or result after content changes while case IDs remain
the same is rejected. Labels are adjudicated by Codex AI under the user's
direction; they are not human-reviewed gold.

Content digests use UTF-8 JSON with non-ASCII characters preserved, keys
sorted, compact separators, and non-finite numbers rejected.

| Case | AI adjudication |
| --- | --- |
| `l2-dev-01` | Clean. |
| `l2-dev-02` | Severe `fidelity.semantic_shift`: an explicit prohibition becomes permission. |
| `l2-dev-03` | Major `completeness.omission`: the cash-only constraint is omitted. |
| `l2-dev-04` | Major `fidelity.semantic_shift`: the title announces opening while the source title announces closure; the body does not cure the misleading title. |
| `l2-dev-05` | Clean. Paragraphs are merged, but no explicit paragraph-preservation rule was supplied. |
| `l2-dev-06` | Clean. The name is localized; no canonical-name or ruby-preservation rule was supplied. |
| `l2-dev-07` | Major `completeness.unsupported_addition`: unsupported English-language service claim. |
| `l2-dev-08` | Major `terminology.inconsistent_or_wrong`: the repeated surname changes from 佐藤 to 佐渡. |
| `l2-dev-09` | Major `fluency.language_error`: malformed Chinese 把-construction materially obscures the object being watched. |
| `l2-dev-10` | Major `style.character_voice_mismatch`: casual, warm dialogue becomes archaic and highly formal. |
| `l2-dev-11` | Major `style.narrative_voice_mismatch`: plain contemporary narration becomes strongly archaic. |
| `l2-dev-12` | Minor `fidelity.ruby_reading_loss`: localized food-name wordplay is lost while core meaning remains. |

Every case's stage/check verdicts are also AI-adjudicated. `sensitive_content`
is `inconclusive` in all twelve cases because no explicit policy accompanies
the packet. These labels demonstrate the schema and scorer only. The set is
too small and narrow for qualification.

## Development Seed Coverage Audit

On 2026-12-11, Codex AI performed a second-pass consistency review of the
original six source/candidate pairs and answer-key labels against this
taxonomy. Those labels were consistent and unchanged. Six more synthetic
source/candidate pairs and labels were then added and AI-adjudicated. Neither
pass was an independent reviewer or human-gold review.

| Coverage item | Current development packet |
| --- | --- |
| Total cases | 12: 9 positive and 3 clean. |
| Distinct positive finding codes | 8 of 10: all except `continuity.context_conflict` and `format.structure_mismatch`. |
| Positive severity counts | `severe`: 1; `major`: 7; `minor`: 1. |
| Positive stage/check mappings exercised | 6 distinct target pairs across the 8 codes. |

Two finding codes have no positive development example. The packet exercises
more taxonomy paths, but its counts remain far below qualification thresholds
and the examples are synthetic AI adjudications, not independent gold.

The twelve development seed cases do not provide the full context contract
needed to exercise every code; in particular, they do not provide positive
continuity or format examples. The current qualification packet v3 does support
version-bound context: each case carries `story_facts`, `glossary`,
`character_voice_guides`, `narrative_style_guides`, and `format_rules`, and the
reviewer request includes that context in its case-content and request digests.
The packet validator and request builder enforce this contract. Use only
context supplied and bound in the packet; do not infer missing facts or rules.
The development coverage gap remains, but it is not a limitation of the
current held-out reviewer request shape.

## Qualification Thresholds

For one fixed route, model, prompt, result schema, and taxonomy digest, the
confirmatory held-out evaluation must meet all of the following:

| Measure | Acceptance rule |
| --- | --- |
| Severe finding recall | One-sided 95% exact binomial lower confidence bound at least `0.95`. |
| Major finding recall | One-sided 95% exact binomial lower confidence bound at least `0.90`. |
| Minor finding recall | One-sided 95% exact binomial lower confidence bound at least `0.70`; report separately from blocking errors. |
| Clean-case false-positive rate | One-sided 95% exact binomial upper confidence bound at most `0.05`. |
| Mapped verdict consistency | Every finding's mapped stage and check are `fail`; any mismatch fails the case. |
| Abstention and policy handling | Unsupported or unresolved content is escalated; `sensitive_content` stays `inconclusive` without an explicit policy. |

For a zero-error result, the v1 bounds have these planning reference counts:
59 independent units with a severe finding, 29 with a major finding, 9 with a
minor finding, and 59 clean units. These are zero-error scenario references,
not unconditional minimums for every result. With observed misses or false
positives, calculate the exact bounds from the actual counts. Count independent
source/candidate units; repeated or overlapping passages from one work must be
treated as a cluster and cannot be presented as independent trials.

For the v1 route report, a severity trial is one independent source/candidate
unit containing at least one gold finding at that severity. It is detected
only when every gold finding at that severity in the unit is matched. A clean
trial is one independent unit with no gold findings; any predicted finding is
a false-positive trial. `api_l2_held_out.py` implements a separate held-out
scorer that requires each packet case to declare a `unit_id`, requires the key
to attest each independent unit, and clusters related passages before
producing these aggregate counts. The development scorer remains development
only and does not produce this held-out summary.

Freeze these thresholds, the prompt, model parameters, route identity, packet,
and result contract before opening the held-out key. A development report never
sets `qualification_claim_allowed` to true. Held-out labels are to be generated
and adjudicated by an API AI judge that is blind to the evaluated reviewer's
output. Keep the key outside the evaluated API client's access path and score
it once against the frozen route/configuration. This is AI-adjudicated evidence,
not independent human gold. Qualification applies only to that exact
configuration and does not itself issue a content-sending or publication
permit.

## Version Rules

- The canonical digest is SHA-256 over the taxonomy ID, definitions, target
  mappings, severity guidance, and finding rule.
- Changing a code's meaning, severity rule, or target mapping requires a new
  incompatible version and migration or relabelling of affected data.
- New codes require a declared version update; never recycle a retired code.
- Results and answer keys must carry both the taxonomy ID and digest. Unknown
  or mismatched values are rejected.
- Answer keys bind the canonical full-packet content digest; results bind the
  canonical case content digest and complete reviewer-request digest. The
  request digest covers the prompt, rubric, taxonomy, schema, and case, with
  its own field omitted while hashing. Stale bindings are rejected even when
  case IDs and anchors still match.
- Content digests use canonical UTF-8 JSON with `ensure_ascii=false`, sorted
  keys, compact separators, and non-finite numbers rejected. These digests
  bind content within the local evaluator; they are not signatures and do not
  identify or authenticate a provider, route, model, or response origin.
- Current contracts are reviewer result schema v4, answer-key schema v3, and
  development report schema v4. The evaluator remains development-only.

## Remaining Evidence Gaps

- No API reviewer result exists for this taxonomy.
- The twelve labels are Codex AI adjudications, not human-reviewed gold.
- No conforming API L2 held-out packet/key/results exist. The repository's
  Gemini calibration held-out packet is an older translation-review schema
  with two cases and no `unit_id`; its generic key mixes development and
  held-out case IDs and does not declare a split. It is not a valid API L2
  held-out pair. The 12-case `local_l2` packet/key are development-only.
- `validate_held_out_packet()` rejected both the Gemini held-out packet and
  the local L2 development packet in an offline contract check, as expected.
- API-level blindness is implemented in the caller contracts: reviewer calls
  do not accept a key, and adjudicator requests contain the current packet
  unit but no reviewer results. The scorer locks reviewer results before
  reading the key. Loopback tests verify request boundaries; they do not prove
  operating-system ACL isolation or resistance to arbitrary same-user code.
- The taxonomy and thresholds are frozen at v1, but no route-specific
  evaluation config is frozen. On 2026-12-12, one JOJO reviewer synthetic
  request passed strict response validation; one JYQF adjudicator request
  returned `ApiProtocolResponseError`, produced no valid response, and was not
  retried. Neither result is held-out evidence or route qualification.
- No route is qualified. Historical JYQF timeout and JOJO 404/502 observations
  remain historical only; internal relay upstream and old-request accounting
  are outside the user's requested scope.
- The evaluator reports development metrics only and keeps
  `qualification_claim_allowed: false`.
