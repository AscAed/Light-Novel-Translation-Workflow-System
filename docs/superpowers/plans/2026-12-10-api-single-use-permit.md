# API Single-Use Permit Plan

Date: 2026-12-10
Status: Permit core verified; receipt/prerequisite issuer contract implemented; production integration gated

## Goal

Implement option A's in-process API permit and durable pre-send intent. Ordinary
process termination must not make an unresolved request eligible for automatic
resend. Restoring older local state is outside the selected threat model.

## Scope and Boundaries

- Bind one permit to a stable intent ID, run, bundle digest, approval digest,
  policy/profile digests, provider, endpoint, protocol, model, granted data
  categories, operation, exact serialized body digest, and expiry.
- Persist a content-free `sent_unknown` intent with create-only semantics and
  flush it before returning a permit. Keep the permit only in process memory.
- Consume a permit once under a lock at the shared outbound network gate.
  HTTPX hooks and the aiohttp adapter already converge on that gate.
- Keep workflow issuance, content preflight, API L2 qualification, and
  publication fail-closed. Route-specific qualification and real approval
  evidence are not complete, so this stage does not wire a production issuer.
- Route qualification receipts use the separately selected A contract:
  versioned JSON with strict schema, freshness, and active-route revalidation.
  Unsigned local modification is outside this receipt contract's protection.

## Stages

1. **Contract tests**: cover missing/changed binding denial, duplicate intent,
   concurrent single consumption, and recovery after a child process exits
   after persisting an intent.
   Acceptance: all tests use synthetic values and temporary directories; no
   external Provider request is made.
2. **Permit core**: add validated immutable bindings, create-only durable intent
   storage, short-lived in-memory permit state, and a context-bound transport
   consumer.
   Acceptance: intent files contain digests and metadata only; a consumed,
   expired, mismatched, or previously claimed intent never sends.
3. **Gate integration**: make the existing shared network gate consume the
   context-bound permit while preserving the synthetic loopback exception.
   Acceptance: HTTPX and aiohttp continue to call the same gate; no workflow
   can issue a production permit in this stage; content, L2, and publication
   gates remain independent and fail-closed.
4. **Documentation and handoff**: record option A, the rollback exclusion,
   completed local evidence, and next integration/qualification work.
   Acceptance: decision, route, development, roadmap, and handoff statements
   match the source and test results.

## Dependencies and Verification

- Stage 2 depends on Stage 1's contract.
- Stage 3 depends on the permit consumer and tests.
- Stage 4 records only checks run on this checkout.
- Run the focused tests with the repository synthetic-mode runner, then run
  `py_compile` on changed Python files and `git diff --check`.
- Do not run live API probes or local AI inference.

## Remaining Work After This Plan

- Connect issuance to verified run/bundle, approval, current grants/profile,
  and a real route-specific qualification report without opening any gate
  prematurely. The current issuer checks caller-supplied validator outputs;
  no production workflow calls it.
- Audit automatic retries and provider fallback at every route before any
  production permit can be issued.
- Verify only local connectivity to the configured relay endpoint when the
  required local proxy is available. Upstream investigation and historical
  request accounting are outside the current user scope.
