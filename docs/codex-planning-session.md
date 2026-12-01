# Codex planning session (raw)

Three rounds, in order. Model `gpt-6-luna`, read-only sandbox, snapshot of HEAD plus the pitch documents. The prompts I sent are shown first in each round. Codex's line citations were not all correct; see [improvement-plan.md](improvement-plan.md).

---

## Round 01: my prompt

> You are a senior engineer advising on what to build next in a project called Flowify. This is a multi-turn working conversation: I will push back and ask follow-ups, and we will converge on a short, ordered list of improvements. Work in the repository in your current directory (a read-only snapshot; do not try to modify anything).
> 
> WHAT FLOWIFY IS
> Flowify ranks the changed functions in a pull request by how far a mistake can travel, using a static call graph of the whole repository. Backend: FastAPI (backend/app), frontend: React + ReactFlow + Zustand, plus an MCP server. Read README.md, docs/change-risk.md, docs/accuracy.md, docs/enterprise-pitch.md and docs/enterprise-pitch-feedback.md first. The pitch feedback is from simulated enterprise buyers (stress test, not real market data).
> 
> WHAT THE PANEL SAID (summary)
> - Yes to an offline backtest on their own incident history, no to a pilot, because blockers are things not built yet.
> - "10 of 13" culprit recall is a fit (thresholds tuned on the same 13 regressions), not a validation. False-note rate of the Claude notes is unmeasured.
> - Nobody wants another UI. They would use a PR comment or JSON into an existing bot.
> - Java and Kotlin matter to some (name-based regex resolution, contract checks are Python only). Recall of the call graph is 40 to 52 percent on three Python libraries.
> - Reviewer state lives in the browser (no audit record, no SSO). No sandbox for the test runner. No hard switch to remove the model path. No source-host app.
> 
> YOUR TASK FOR THIS TURN
> 1. Read the code and docs enough to judge what is real. Do not trust the docs where the code disagrees; tell me where they disagree.
> 2. Propose the 8 improvements that would most increase the chance this project becomes something a team actually adopts. For each: what it is, why it matters (tie it to the panel feedback or to a defect you saw in the code), the files it would touch, a rough effort in days, and the risk of doing it.
> 3. Say which 3 you would do first and which you would refuse to do even though they sound attractive.
> 4. Name the single weakest part of the codebase as it stands today, with file and line.
> 
> Be blunt and specific. Cite files and lines. Keep the answer under 900 words.

## Round 01: Codex reply

﻿I’ll inspect the five requested docs first, then trace the implementation paths they describe—scoring, notes, integrations, reviewer state, and test execution—and check claims against code. I’ll keep this read-only and ground the recommendations in file/line references.

The docs describe a substantial review workflow, but I’m checking whether the backend actually provides the promised persistence, boundaries, and machine interface. I’m also separating the graph benchmark from the incident-ranking evidence: they measure different things.

#### What the repository actually supports

The requested docs are broadly candid, and the code confirms several key limits. The risk score is a heuristic, not a bug probability ([change_risk.py](backend/app/change_risk.py); [docs/change-risk.md](docs/change-risk.md:25)). The recall figures come from three Python libraries and test-executed calls; they are not broad language or production validation ([docs/accuracy.md](docs/accuracy.md:9), [docs/accuracy.md](docs/accuracy.md:34)). The 10-of-13 culprit result is tuned on those same 13 regressions, and the note false-positive rate is explicitly unmeasured ([docs/change-risk.md](docs/change-risk.md:31), [docs/change-risk.md](docs/change-risk.md:133)).

The main mismatch is in the product story: the README leads with a review queue and says reviewers use a one-click UI flow, while the panel says teams want PR comments or JSON in their existing bot. The repo does have a CLI table and API JSON ([docs/change-risk.md](docs/change-risk.md:173)); it does **not** have a source-host app, which the pitch acknowledges ([docs/enterprise-pitch.md](docs/enterprise-pitch.md:146)). Reviewer checks are browser-local, not an audit record ([frontend/src/store.js](frontend/src/store.js:165), [docs/change-risk.md](docs/change-risk.md:170)). The README’s local author note is written to `.flowify/review.json`, but that is self-reported, not centrally attributable ([review_queue.py](backend/app/review_queue.py:214)).

#### Eight improvements, in priority order

1. **Run a frozen, held-out backtest and publish raw per-change results.** Compare against random-top-3, lines changed, and existing review signals; report misses and Must-check sizes on clean changes too. This addresses the panel’s central credibility objection. **Files:** `benchmarks/regressions/`, new evaluation protocol/results docs, `docs/accuracy.md`. **Effort:** 5–10 days. **Risk:** results may show the ranking adds little; that is still the evidence needed before building a pilot.

2. **Make PR JSON a supported, versioned contract.** Include stable finding IDs, changed-line links, confidence/coverage gaps, score version, and update/dismissal semantics; document a bot integration path. This fits existing review systems better than another UI. **Files:** `backend/app/pr_impact.py`, `backend/app/main.py`, API schema/docs, `.github/workflows/pr-impact.yml`. **Effort:** 4–7 days. **Risk:** consumers may treat noisy rankings as gates unless uncertainty is explicit.

3. **Add a hard model-free build and prove it is model-free.** An environment setting is not the same as removing the model path; the panel specifically asks for an air-gapped artifact. **Files:** `backend/app/llm_provider.py`, `backend/app/ai_review.py`, packaging/build workflow, docs. **Effort:** 3–6 days. **Risk:** a split build increases release and support burden.

4. **Sandbox test execution, or remove it from reviewer-facing product flows.** `run_tests` executes repository pytest code with the repo’s interpreter and no isolation ([review_queue.py](backend/app/review_queue.py:158)). **Files:** `backend/app/review_queue.py`, `backend/app/main.py`, deployment docs. **Effort:** 5–10 days. **Risk:** sandboxing can break tests that depend on local tools or services.

5. **Create durable, attributable review records.** Record reviewer identity, commit, score version, checked/flagged findings, and exportable history. Browser storage cannot support audit. **Files:** `frontend/src/store.js`, `backend/app/main.py`, new persistence module, auth/config. **Effort:** 8–15 days. **Risk:** identity and retention choices add operational and privacy requirements.

6. **Measure and improve graph coverage before expanding claims.** Track recall and ranking impact by resolver tier and language; prioritize Python gaps first, then Java/Kotlin with real parser and dependency-resolution work. **Files:** `benchmarks/accuracy/measure.py`, `backend/app/graph_builder.py`, language adapters, `docs/accuracy.md`. **Effort:** 10–20 days for a meaningful Java/Kotlin slice. **Risk:** static resolution may remain too incomplete to justify ranking in dynamic or DI-heavy systems.

7. **Measure false-note rate on clean changes.** The current planted-bug evaluation cannot estimate it because every sent chunk had a bug ([docs/change-risk.md](docs/change-risk.md:133)). **Files:** `benchmarks/ai_review/`, `backend/app/ai_review.py`, evaluation docs. **Effort:** 3–6 days. **Risk:** a high false-note rate may mean the feature should stay off or be dropped.

8. **Publish the adoption and security basics: licence, SBOM, threat model, data-flow, build provenance.** These are explicit procurement blockers, not pitch polish ([docs/enterprise-pitch-feedback.md](docs/enterprise-pitch-feedback.md:334)). **Files:** repository root, CI/build workflows, deployment docs. **Effort:** 4–8 days. **Risk:** disclosure may expose maintenance or dependency weaknesses that then need remediation.

#### First three; attractive work to defer

I’d do **1, 2, and 3 first**: establish whether the signal generalizes, make the output usable where teams already review, and produce the model-free artifact required for a credible offline evaluation. I’d defer the full audit/SSO system until a team demonstrates need through the backtest.

I would **refuse to build a richer review UI**, **claim enterprise Java/Kotlin support based on name matching**, or **expand Claude notes before measuring clean-code false positives**. Each sounds like visible progress but leaves the adoption blockers intact.

**Weakest part today:** the unsandboxed test runner in [review_queue.py](backend/app/review_queue.py:169): it runs tests from the reviewed repository directly as a subprocess. The no-shell invocation helps with command injection, but it does not contain arbitrary code execution.

---

## Round 02: my prompt

> Good first pass. I agree with the direction and I checked a few of your citations: the unsandboxed run_tests at review_queue.py:158 is right, but "frontend/src/store.js:165" is not the reviewer-state code (that line is a comment about reviewTarget); checked and flagged state is in frontend/src/components/QueuePanel.jsx (reviewRecordKey / readRecord / writeRecord, lines 7 to 14) and ReviewPanel.jsx. Be careful with line numbers: only cite what you actually opened.
> 
> Now I want to push on five things. Answer each in turn, concisely, and change your list where I am right.
> 
> 1. YOUR ITEM 3 (model-free build) LOOKS OVERSIZED. ai_review.py already imports anthropic lazily inside _client(), and ai_review.available() is the only gate. But llm_provider.py is a separate, much larger model path (ingest summaries, many providers, line 1145 calls api.anthropic.com directly over HTTP) and it defaults to the heuristic provider. So "model-free" has two paths, not one. Propose the cheapest design that makes "no model call can happen" true and checkable: for example one env switch that makes both paths refuse, plus a test that fails if any network call is attempted during an ingest-and-review run. Is that 1 day or 5? Is a separate build ever needed?
> 
> 2. YOUR ITEM 1 (held-out backtest) IS THE KEY ITEM AND YOU WERE VAGUE. Design the protocol concretely. How do we mine culprit/fix pairs automatically from public git history without hand labelling (git revert commits? "Fixes #" links? both have bias)? Which 3 to 5 public repositories, and why those (language, test culture, size)? What exactly is the primary metric, what are the baselines, and how many incidents do we need before a result of, say, 60 percent in Must check is distinguishable from the best baseline? Give the arithmetic, not "enough". Also say how we stop ourselves from retuning after seeing results.
> 
> 3. YOUR ITEM 2 (versioned JSON contract). What is the minimum schema that a bot could depend on? Say what we already have in GET /review (look at pr_impact.review's return value and the chunk fields) versus what is missing, and what you would explicitly NOT add. One paragraph, then a short field list.
> 
> 4. YOUR "WEAKEST PART" (test runner). Give me a 1-day option that is not a full sandbox: for example refuse unless an explicit opt-in is set, and never run for branches opened from the queue (untrusted) but only for the author's own working copy. Is that defensible, or is it security theatre? What is the smallest thing that is honest?
> 
> 5. WHAT DID YOU LEAVE OFF? Looking at the code (not only the docs), name two improvements to correctness or maintainability that are not on your list of eight and that matter more than your items 5 and 6. For example: duplicated logic, silent error handling, places where a score can be wrong without a confidence signal, tests that cannot fail. Cite file and line only for lines you opened.
> 
> Finish with a revised ordered list of at most 8 items, each with effort in days and what would make us drop it. Under 900 words.

## Round 02: Codex reply

﻿I’ll verify the exact functions and fields you called out, then tighten the protocol and effort estimates against the implementation. I’ll cite only lines I open in this pass; for the statistical power calculation I’ll state the assumptions so the threshold is auditable.

You’re right about the reviewer-state citation. I opened the actual code this pass: [QueuePanel.jsx](frontend/src/components/QueuePanel.jsx:5) stores the record in `localStorage`, and [ReviewPanel.jsx](frontend/src/components/ReviewPanel.jsx:526) reads and writes it. My earlier `store.js` citation was wrong.

#### 1. Cheapest checkable model-off design

Use one `FLOWIFY_NO_MODEL=1` switch at both model entry boundaries: provider construction/calls in `llm_provider.py`, and `ai_review.available()` plus `review_one()` in `ai_review.py`. Make either path fail closed with a distinct “disabled by policy” result; do not silently fall back to another provider. The Claude review currently gates on `available()` ([ai_review.py](backend/app/ai_review.py:140), [main.py](backend/app/main.py:940)); the separate provider path includes a direct Anthropic HTTP call ([llm_provider.py](backend/app/llm_provider.py:1143)).

A targeted unit test can assert both paths refuse; an ingest-and-review test can replace HTTP/socket entry points with fail-on-call spies and exercise the switch. **Two days** is credible for switch, tests, and CI. A separate build is unnecessary for the backtest if the code is pinned, switch is enforced, and the offline run blocks network. A stripped build helps procurement assurance later, but it does not replace the runtime test or network isolation.

#### 2. Concrete held-out backtest

Freeze the scoring commit and protocol hash before running; use **Django, pandas, TypeScript, and Spring Boot** for mature tests across Python, TypeScript, and Java. Exclude Click, Jinja, and Flask from ranking evaluation because they informed resolver changes. They can remain graph-accuracy benchmarks. Require a minimum size and test suite; publish exclusions and reasons.

Mine candidate pairs mechanically from git history: collect explicit “Fixes/Closes #N” links, revert commits with their reverted SHA, and fix subjects matching “introduced by / broken by / after #N” (the current vLLM pair manifest documents this heuristic at [vllm_pairs.json](benchmarks/regressions/vllm_pairs.json:3)). Deduplicate pairs, verify linked commits exist and touch code, and report each mining source separately. These sources are biased toward reported/fixed incidents, so describe the result as ranking on mined regressions, not all incidents.

Primary metric: **share of identifiable culprit chunks in Must check**, with the **no-incident Must-check fraction and bucket size** reported alongside it. Baselines: random top-3 (average over fixed seeds), top-3 by changed lines, and top-3 by existing review signal if available. For planning power: if the best baseline catches 50% and Flowify catches 60%, a one-sided α=.05, 80%-power independent binomial approximation needs about **150 labeled incidents**: `((1.645√(.5×.5)+.84√(.6×.4))²)/(.10²) ≈ 150`. At a 40% baseline it’s about **35**. Because comparisons are paired, use exact paired bootstrap/sign tests for the final interval; publish per-repo results too. Freeze mining, exclusions, scoring, and metrics before evaluation; no retuning on held-out results. Any change means a new holdout.

#### 3. Minimum JSON contract

`GET /review` already returns graph/base/head/dirty metadata, function and module chunks, pointers, changed/deleted/unmapped files, configuration errors, and per-chunk IDs, hashes, hunks, impact, findings, history, score/band/factors/confidence, and `top` marking ([pr_impact.py](backend/app/pr_impact.py:290), [pr_impact.py](backend/app/pr_impact.py:313)). Missing for a bot contract: explicit schema version, stable finding identity across runs, line-level links, and documented lifecycle/compatibility. Add only:

- `schema_version`, `score_version`, `graph_commit`, `base`, `head`
- chunk `id`, `hash`, `kind`, `path`, `hunks`, `score`, `band`, `bucket`, `confidence`
- `findings[]`: stable `id`, `severity`, `message`, `evidence` (path/line)
- `impact_summary`, `unmapped[]`, `coverage_gaps[]`

Do **not** add generated prose, auth/identity, or a full audit store to this response; those are separate product concerns.

#### 4. Honest one-day test-runner reduction

An opt-in plus “author working copy only” is **not enough**: a malicious test can still execute with the reviewer’s permissions. Also `review_tests` accepts a base and resolves any local checkout, rather than proving author mode ([main.py](backend/app/main.py:972)). The smallest honest one-day change is to **disable the endpoint by default**, require an explicit local-only opt-in, and clearly label it as executing repository code with the current user’s permissions. Restricting it to a working copy reduces accidental exposure, not attack capability; call that risk reduction, not sandboxing.

#### 5. Two higher-priority code issues I omitted

- **Branch queue triage omits module-level changes.** It scores only rows from `pr_impact.analyze()` and estimates new function counts ([review_queue.py](backend/app/review_queue.py:59)); unlike full review, it does not call `module_chunks()`. A config/constant-only change can therefore appear low-risk in the queue.
- **Confidence misses silent graph gaps.** `score_chunk()` lowers confidence for ambiguous names, possible callers, or module-level edits ([change_risk.py](backend/app/change_risk.py:89)); it cannot represent missing edges that produced no ambiguity record. “High” confidence can therefore coexist with poor repository recall. Add a repository/language coverage indicator and carry it into chunks or the review response.

#### Revised ordered list

1. **Frozen held-out backtest** — 10–20 days. Drop the ranking claim if it fails to beat baselines with useful bucket sizes.
2. **Model-off switch and network-spy test** — 2 days. Drop any “offline model-free” claim if a provider path bypasses the gate.
3. **Fix queue triage to include module chunks** — 2–4 days. Drop the queue risk ranking if module edits cannot be mapped reliably.
4. **Versioned JSON contract** — 4–7 days. Drop source-host integration work if no bot consumer adopts the schema.
5. **Explicit graph coverage signal in confidence** — 3–6 days. Drop confidence labels that cannot be tied to measured coverage.
6. **Disable test execution by default; label opt-in honestly** — 1 day. Drop the test-run feature if teams require actual isolation before use.
7. **Clean-change false-note evaluation** — 3–6 days. Drop Claude notes if false alarms outweigh useful findings.
8. **Licence, SBOM, threat model, build provenance** — 4–8 days. Drop enterprise-pilot pursuit if ownership/licensing cannot be resolved.

---

## Round 03: my prompt

> Better. I accept your answers on the model-off switch (one switch, two entry points, a network-spy test, about 2 days), on the test runner (disabled by default, honestly labelled as running repository code with the user's permissions, not called a sandbox) and on the JSON field list. I checked your queue-triage finding against review_queue.py and it is real. Now the hard part.
> 
> 1. YOUR POWER ARITHMETIC KILLS THE PLAN AS WRITTEN. About 150 labelled incidents to separate 60 percent from a 50 percent baseline is not achievable from mined public history, and our only existing evidence is 13 culprits. Be realistic: how many mined pairs could we actually get from Django, pandas and the others? Then say what we CAN honestly claim at, say, 40 pairs: what effect size is detectable, and how should the result be worded so it does not overclaim? Also suggest what to do about it: is "ranking beats the best baseline by a margin we can detect" the right primary claim, or something weaker and more honest (for example a per-incident rank percentile with a confidence interval, or a paired comparison against lines-changed on the same changes)?
> 
> 2. FIRST, A CHEAP STEP: the existing 13 vLLM culprit scores are stored in benchmarks/regressions/results/vllm_scores_2026-11.json, and the replay can compute other rankings on the same changes. Would you compute the two baselines (random top-3, top-3 by changed lines) on those 13 before spending any effort on new repositories, and what would you conclude if lines-changed already catches 8 of 13? Say exactly what the replay would need to record to compute it.
> 
> 3. JAVA IN THE HELD-OUT SET. You included Spring Boot. Contract checks are Python only and Java resolution is name-based, so a Java result would fail for reasons we already know. Should Java be pre-registered as exploratory (reported, not part of the pass criterion)? And is TypeScript in the primary set defensible given the regex parser? Give your call on the primary set (the repositories and languages whose result counts) and the exploratory set.
> 
> 4. YOUR ITEM 5 (coverage signal in confidence). You said missing edges that produced no ambiguity record cannot be seen statically. So what CAN be measured per repository without running its tests? Be specific about what the graph has: resolved call sites, ambiguous call sites, calls to names that resolve to nothing in the repo (external or dynamic). Propose one concrete, honest per-file or per-repo number and where it would be computed and shown. Is 3 to 6 days right?
> 
> 5. FINAL ANSWER: one engineer, four weeks. Give the plan as week 1 / week 2 / week 3 / week 4 with the deliverable of each week, in dependency order, ending with an explicit decision point: what result at the end of week 4 means "continue towards a pilot", what means "stop or narrow the claim". Include the model-off switch, the test-runner default-off, queue triage with module chunks, the JSON contract, and the baselines. Say what you would cut from the 8-item list to make it fit, and which cut you are least comfortable with.
> 
> Under 800 words.

## Round 03: Codex reply

﻿I’ll ground the baseline and coverage proposals in the replay’s actual outputs and graph metadata, then lay out a four-week sequence with a decision threshold that reflects the small sample. I’ll treat public mined-history counts as estimates, not known facts, and distinguish primary evidence from exploratory results.

#### 1. What 40 pairs can tell us

I can’t credibly claim a specific number of eligible pairs for Django or pandas without running and auditing the mining pass. For planning, expect **tens per large repository, not hundreds**: perhaps 10–30 usable pairs each across Django, pandas, and FastAPI, before exclusions for unidentifiable culprit functions. Treat that as a workload estimate, not a result.

With **40 independent pairs**, a one-sided 5% test with 80% power can detect roughly **69% versus a 50% baseline**—about a 19-point difference. Paired comparisons can be more sensitive when the methods disagree on relatively few incidents; the relevant power depends on those discordant pairs, which we don’t know yet.

So I would not make “beats the best baseline by a detectable margin” the primary claim. At 40, report **per-incident culprit rank percentile** and its interval, plus a **paired comparison against lines-changed and top-3 baselines**. Say “on this mined sample, Flowify ranked culprits higher/lower than X,” with raw pairs and uncertainty. Don’t imply validation on ordinary PRs or all incidents. For public pairs, report each repository separately as well as pooled results.

#### 2. Run the cheap baselines first

Yes. The saved results already include changed-function counts and each change’s full score list; the replay has the culprit rank and bucket ([results JSON](benchmarks/regressions/results/vllm_scores_2026-11.json:17), [replay.py](benchmarks/regressions/replay.py:228)). But they do not include each changed function’s line count or rank under lines-changed, so rerun the replay and record per incident: changed chunk ID/name, lines changed, Flowify score/rank, top-3 membership, culprit chunk ID(s), and the same fields for the lines-changed ranking. Random top-3 should be estimated over fixed, published seeds, not one draw.

If lines-changed catches **8/13**, that does not prove it is better; the sample is tiny and paired outcomes matter. But it means Flowify’s 10/13 is only a two-incident lift over that baseline on this tuned sample. That sharply weakens the case for the score until the paired records show where Flowify wins and loses.

#### 3. Languages and repositories

**Primary: Python only**—Django, pandas, FastAPI. This is the language with AST parsing and Python contract checks; keep the primary claim scoped to it. **Exploratory: TypeScript and Java**, reported separately, excluded from the pass criterion. TypeScript’s regex parser makes a primary result hard to interpret; Java’s name-based resolution and Python-only contract checks do too. Exploratory results can identify parser gaps, not establish language support.

#### 4. Honest static coverage number

The graph has resolved call edges and per-function `unresolved_calls` records, including candidate counts; unresolved records are capped at 12 per function ([graph_builder.py](backend/app/graph_builder.py:1214), [graph_builder.py](backend/app/graph_builder.py:1246), [graph_builder.py](backend/app/graph_builder.py:1250)). Those records can distinguish ambiguous names from names with no in-repo candidate, but “no candidate” mixes external calls with dynamic dispatch. Also, because unresolved records are capped/deduplicated, the graph cannot currently provide a complete denominator of call sites.

First add uncapped per-file counts at resolution time: resolved, ambiguous-with-in-repo-candidates, and no-in-repo-candidate; publish their proportions with the caveat that these are **parser-observed call expressions**, not real runtime coverage. Compute in `graph_builder.py`, return repository totals in the graph/review metadata, and show them beside rankings. **3–6 days** is plausible if counts can be retained without changing graph storage broadly; the honest denominator and API propagation are the work.

#### 5. Four-week plan, one engineer

**Week 1 — Baselines and protocol.** Extend replay to emit per-chunk line-change ranks and fixed-seed random top-3 outcomes; rerun the 13 vLLM pairs. Freeze the public mining rules, exclusions, metrics, and code hash before any new-repo results.

**Week 2 — Safety and queue correctness.** Add the shared model-off switch and network-spy test; make test execution default-off with explicit warning/opt-in; include module-level chunks in queue triage.

**Week 3 — Bot contract.** Add the versioned JSON schema and document compatibility. Validate stable IDs and line evidence using saved replay cases.

**Week 4 — Small held-out run and decision.** Mine and report eligible pairs from Django, pandas, and FastAPI; publish raw per-incident ranks, baselines, intervals, exclusions, and static coverage counts if feasible.

**Continue toward a pilot** only if the held-out results show a consistent paired ranking improvement over lines-changed/random baselines, without an unmanageably large Must-check bucket—and the result is not driven by one repository. **Stop or narrow the claim** if Flowify does not improve culprit ranking, or results vary sharply by repository. Forty pairs cannot establish a 10-point advantage over a 50% baseline; treat this as a falsification screen, not proof.

To fit four weeks, cut the full SBOM/threat-model/build-provenance package, durable audit/SSO, and clean-code Claude evaluation. I’m least comfortable cutting the SBOM/provenance work: it limits backtest portability, but it does not answer whether the core ranking signal adds value.
