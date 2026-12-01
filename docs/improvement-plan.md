# What to build next

Decided in a working session with Codex (`gpt-6-luna`, read-only, on a snapshot of the repository at HEAD plus
the pitch documents) over three rounds of questions, with my own checks against the code. The raw replies are in
[codex-planning-session.md](codex-planning-session.md). Nothing here is built yet.

## The one finding that changes the order

Flowify's central claim is that ranking changed functions by blast radius puts the culprit in front of the
reviewer. The only evidence is 13 culprits, with thresholds tuned on the same 13, and **nobody has compared it
with "largest by lines changed"**. If that trivial baseline already catches 8 of 13, then 10 of 13 is a
two-incident lift on a tuned sample, and most of the work below is premature. So the first task is the cheapest
one and it gates the rest.

## The plan (one engineer, four weeks)

| When | Deliverable | Effort | Drop it if |
|---|---|---|---|
| Week 1, days 1 to 2 | **Baselines on the existing 13 vLLM cases.** Extend `benchmarks/regressions/replay.py` to record, per incident, each changed chunk's lines changed, its Flowify score and rank, top-3 membership, the culprit chunk, and the same for a lines-changed ranking and a random top 3 averaged over fixed published seeds. **Decision gate:** if lines-changed is within about two incidents of Flowify, stop and rethink the scoring before building anything else. | 2 days | n/a: this is the gate |
| Week 1 | **Freeze the held-out protocol**: mining rules, exclusions, metrics, and the code hash, committed before any new repository is scored. | 1 to 2 days | |
| Week 2 | **Model-off switch.** One `FLOWIFY_NO_MODEL` setting that makes both model paths refuse and fail closed: `ai_review.available()` and `review_one()`, and the provider construction and calls in `llm_provider.py` (it has its own direct call to the Anthropic API). A test with network spies fails if any call is attempted during an ingest-and-review run. No separate build. | 2 days | a provider path bypasses the gate |
| Week 2 | **Test runner off by default**, enabled only by an explicit local opt-in, labelled as running repository code with the user's permissions. Not called a sandbox: restricting it to the working copy reduces accidents, not attack capability. | 1 day | teams demand real isolation first |
| Week 2 | **Queue triage includes module-level chunks.** `review_queue.triage` scores only functions, so a branch that changes a constant or a config table can sit low in the queue. | 2 to 4 days | module edits cannot be mapped to the base graph reliably |
| Week 3 | **Versioned JSON contract for bots.** Add `schema_version`, `score_version`, `graph_commit`, stable finding ids, `bucket`, `impact_summary`, `unmapped[]`, `coverage_gaps[]` to `GET /review` and document compatibility. No generated prose, no identity, no audit store in this response. | 4 to 7 days | no bot consumer wants it |
| Week 4 | **Held-out run on Python repositories** (Django, pandas, FastAPI) under the frozen protocol. Report per-incident culprit rank percentile with intervals, a paired comparison against lines-changed and random, per-repository and pooled, plus exclusions. | 5 days | |
| Week 4, if time allows | **Static coverage counts**: uncapped per-file counts of resolved, ambiguous-with-in-repo-candidates, and no-in-repo-candidate call expressions, shown beside rankings with the caveat that they are parser-observed, not runtime coverage. | 3 to 6 days | the denominator cannot be made honest |

**Decision at the end of week 4.** Continue toward a pilot only if the ranking is consistently ahead of
lines-changed and random across repositories, is not driven by one repository, and keeps Must-check small. Stop,
or narrow the claim, if it is not ahead of lines-changed or varies sharply by repository.

**What the held-out run can and cannot say.** Tens of mined pairs per repository is a planning estimate, not a
count. About 40 independent pairs can detect roughly 69% against a 50% baseline (a 19-point gap); the 150
incidents needed to separate 60% from 50% will not exist. So the run is a falsification screen, and the result
is worded as "on this mined sample, ranked culprits higher or lower than X", never as validation on ordinary
changes. Mined pairs (reverts, "fixes #N") are biased toward reported and fixed incidents, which the report says.

**Primary versus exploratory.** Python only counts toward the decision, because it is the language with AST
parsing and contract checks. TypeScript and Java are reported separately as exploratory; a Java result would fail
for reasons already known (name-based resolution, Python-only contract checks) and would only locate parser
gaps.

## What we are not doing, and why

- **Not building a richer review UI.** Every buyer persona said they would not open another app.
- **Not claiming Java or Kotlin support** from name matching.
- **Not expanding the Claude notes** before the false-note rate on clean changes is measured. Until then the
  notes stay off and out of the pitch. (The earlier pitch draft had this measurement as step A; this plan moves
  it out of the first four weeks. The cost is that the unmeasured claim stays unmeasured.)
- **Not building durable audit records, SSO or a source-host app** in these four weeks. They matter for a pilot
  and not for the question of whether the ranking works.
- **SBOM, threat model, build provenance and licence terms are deferred**, not dropped: Codex was least
  comfortable with this cut. They are needed before any code runs on someone else's machine beyond the backtest.

## Where I disagree with, or could not confirm, Codex

- Its first reply cited `store.js:165` for reviewer state; that line is a comment. The state is in
  `QueuePanel.jsx` (lines 7 to 14) and `ReviewPanel.jsx`. Its later citations were re-opened by it; I verified
  only the ones I name here.
- **Checked and agreed:** `review_queue.py` `run_tests` runs repository code with no isolation, and `triage`
  does not score module-level chunks. `review_tests` takes any base, so restricting it to the working copy
  would need a code change to be true at all.
- **Not verified by me:** the claim that unresolved call records are capped at 12 per function in
  `graph_builder.py`, and the 3 to 6 day estimate for coverage counts.
- Its effort figures are estimates from reading the code, not measurements. I think "queue triage with module
  chunks" may be closer to 2 days than 4 because `module_chunks` exists, but I have not tried it.
- Its power arithmetic is the standard two-proportion approximation. At a 40% baseline about 35 incidents
  suffice; at 50%, about 150 for a 10-point gap; about 40 for a 19-point gap.
