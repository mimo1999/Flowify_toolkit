# Flowify: where to look in an AI-generated change

A pitch for an internal champion. It is written to be read by you first, then forwarded in pieces. Every number
in it comes from a measurement in this repository (links at the end); anything not measured, or not built, says
so. Section 9 is the proposal, section 11 lists what does not exist yet, section 12 is a draft email, section 13
is a demo script. It was tested on a panel of simulated buyers (see `enterprise-pitch-feedback.md`), and the
changes that came out of it are in this version.

<!-- brief:start -->
## 1. The 90-second version

**The problem.** AI coding agents made writing code cheap. Reading it did not get cheaper. A reviewer handed a
40-file diff sees every hunk looking alike, reads from the top, tires, and approves. The three functions that
can hurt production are not marked, and what they can break (callers in other files and services) is not in
the diff at all.

**What Flowify does.** It builds a static call graph of the whole repository and then ranks every changed
function by how far a mistake in it can travel: a 0 to 100 score where every point belongs to a named factor
(how many functions depend on it, whether an API endpoint reaches it, whether any test is in its caller chain,
whether the signature changed, whether past reverts or hotfixes touched the file). The reviewer opens a queue
of branches, sees **Must check / Worth a glance / Skim** instead of an alphabetical file list, and for each
change sees the callers it can break, the tests that reach it, and findings from deterministic AST checks (a
caller that can no longer bind to the new signature, a function that now shadows an import, a changed default
that four callers rely on). An optional Claude pass writes notes, and a note is kept only if it quotes a line
the model was actually shown. The author gets the same view before asking for review: run the tests that reach
each change, write a note, split the change when it holds unrelated parts.

**What it is not.** It does not find bugs in general and it does not approve anything. It tells a person where
to spend limited attention, and shows its reasoning so the person can disagree.

**Evidence so far.** Call-graph precision of 96% to 98% on edges the tests could judge (recall 40% to 52% on
three open-source libraries, which is why it also lists "possible callers" it could not confirm). On 13 real
vLLM regressions, "score of 40 or more, or top 3 of the change" put the culprit in Must check 10 times,
with at most 12 Must-check items on a 275-function PR; the old fixed cut-offs caught 2. Those cut-offs were
tuned on the same 13, so this is a fit, not a validation. On a diff with five
planted bugs the static checks flagged four, and Claude (Haiku 5.5, about $0.006 for the run) found the bug in
all three chunks it was sent. Small samples, one language, one main repository: we say so below.

**The ask.** Not a purchase. First an offline backtest on your own history under a protocol frozen in
advance: an isolated machine, a read-only clone, no network, no model, culprits named by your own engineer, and
a report that shows the misses and the false alarms next to two simple baselines. Only if that holds, and only
after the items in section 11 exist, a six-week pilot.
<!-- brief:end -->

---

## 2. The problem in enterprise terms

**Throughput mismatch.** Authoring capacity now scales with agents. Review capacity scales with senior
engineers, who are the scarcest people on the team and the ones asked to read more code every month.

**The diff view hides blast radius.** A diff shows what changed, not what depends on it. A six-line edit to a
shared helper and a six-line edit to a private formatter look the same in the review UI. The difference is in
the call graph: one is reached by 140 functions across four services and an API endpoint, the other by one.

**The cost shows up later and elsewhere.** Reverts, hotfixes, incident reviews, change-management findings,
audit questions about "who reviewed this and what did they look at". None of those are measured at review
time, so nobody sees the trade being made.

**What exists today, and what is missing.** Linters and SAST scan the code in the diff. Code-review bots
comment on the diff. CODEOWNERS routes a change by path, not by impact. Coverage percentages describe the
repository, not this change. What is missing is the connection between the diff and the rest of the system:
"this change is reached by N functions, M endpoints and K services, and no test is in the chain." Flowify is
that connection. (This describes the categories as we understand them. Your own review tooling may already do
some of it; the backtest is how to find out whether Flowify adds anything beyond it.)

---

## 3. What a reviewer actually does with it

1. **Queue.** The home screen lists branches ahead of the base (last 30 days, widenable to a year), each
   ranked by its worst change. The scores are estimates from the loaded graph and are labelled as estimates.
2. **Open a branch.** Flowify checks it out into its own throwaway `git worktree` (at most five, oldest evicted)
   and ingests it, so nothing in the reviewer's own checkout moves.
3. **Buckets under a verdict strip.** Must check (the change's top three, anything critical or high, anything
   with a `breaks` finding), Worth a glance, and Skim (collapsed, one click marks all skimmed). The strip
   counts must-check items, contract breaks, untested changes, "could be split into N parts", and Claude notes.
4. **Evidence for each change**, in the order a reviewer needs it: the author's note, static findings and
   Claude's notes, then the diff, then the callers that did not change with it ("did you forget these?"), then
   folded "what it can reach" (services, endpoints, tests) and "why this score".
5. **Check or flag.** `x` checks, `f` flags with a note. State is keyed by a hash of the change, so an edited
   change comes back as "changed since you checked" and a re-review shows only those.
6. **Finish.** One click copies a Markdown summary for the PR: what was checked, what was flagged, what was
   skimmed.

**The author's side.** "My working copy" opens the same screen before review is requested. The author runs
the pytest tests that reach each change (ids come from the graph, never from a request), writes a note, and
saves `.flowify/review.json` into the branch. The reviewer sees it as self-reported and sees it go stale when
the code moves. The "could be split" hint appears when the change holds groups of functions that share
nothing.

**Where else it shows up.** A CI script prints a ranked PR comment with a collapsed "why these scores" block.
The same data is JSON from the API and an MCP server, so a review agent can take "what to look at first" as
input instead of rediscovering it.

**Under the hood.**

```
repo ─▶ parse (Python AST; regex parsers for JS/TS/Java/C) ─▶ call graph with confidence per edge
git diff (merge base..head) ─▶ changed functions + module-level edits ─▶ score (named factors)
      ├─▶ deterministic contract checks (merge-base AST vs head AST)
      ├─▶ incident history (revert/hotfix/rollback commits in 12 months)
      └─▶ optional Claude notes ─▶ grounding gate ─▶ shown separately, never moves a score
```

---

## 4. Why the score deserves a hearing

**It explains itself.** Nine factors, each with a cap and a plain-language reason: reach (30), exposure to
endpoints (20), no test in the caller chain (15), kind of edit (15), size (8), centrality (6), services crossed
(6), contract findings (10), incident history (8). Capped at 100. The score ranks blast radius, not
probability of a bug, and the UI says so.

**Confidence is separate from risk.** Thin evidence (a method name shared by many functions, a module-level
edit) lowers confidence, and never lowers the score. It raises a floor, so uncertainty cannot make a change
look safe.

| Claim | Evidence | How much to trust it |
|---|---|---|
| The call graph's edges are mostly right | Precision on edges the tests could judge: click 95.8%, jinja 96.7%, flask 83.2%; Flowify's own code 98.9% | Good. Three libraries, all well tested and pure Python; application code with heavier framework use will score lower. |
| The graph is incomplete | Recall: click 52%, jinja 51%, flask 40%; own code 96.8% | A known limit. Unresolved calls surface as "possible callers" so a gap shows as a warning, not silence. |
| Ranking within a change finds the culprit | 13 vLLM regressions: culprit in the change's top 3 ten times (77%); fixed cut-offs caught 2 | A fit, not a validation: the thresholds were tuned on these same 13, in one repository. A frozen-protocol run on repositories we did not tune on is step A in section 9. |
| Must check stays small | At most 12 items on a 275-function PR; 3 on four of the seven large (15+ change) PRs in the replay | Measured on the same replay. |
| Static contract checks catch real breaks | 4 of 5 planted bugs flagged (two redefinitions, a changed constant, an unused parameter) | Planted bugs are easier than organic ones. The torch-version string comparison got no finding. |
| Claude's notes are grounded and useful | 3 of 3 must-check chunks, 0 notes dropped by the grounding gate; Opus 5.5 about $0.20, Haiku 5.5 about $0.006 for the run | Three chunks, every one holding a bug. **The false-note rate is unmeasured.** |

---

## 5. What we have not proven

Putting this first in your forward is a feature: the people who will test it will find these in an afternoon.

- **False notes.** Claude was only run on chunks that contained a planted bug. How often it invents a
  problem in clean code is unknown. The pilot measures it (section 9).
- **Calibration sample.** 13 culprits from one repository (vLLM). Bands will move on your code. Re-calibration
  is a script, `benchmarks/regressions/replay.py`, not a rewrite.
- **Language coverage.** Contract checks are Python only. JavaScript, TypeScript, Java and C/C++ use regex
  parsers that resolve calls by name; their scores are hints.
- **Service boundaries.** Calls over HTTP, gRPC or queues between deployed services are mostly invisible to a
  static call graph. "Services" come from an optional `flowify.services.json` or directory prefixes.
- **Scale.** Ingest limits were reasoned for a 512 MB host and tested on repositories up to vLLM size. A
  large monorepo is untested.
- **Multi-user.** Checked and flagged state lives in the reviewer's browser. `.flowify/review.json` is the
  only shared channel. No SSO, no accounts, no shared dashboard.
- **Source-host integration.** There is a CI script for a PR comment. There is no GitHub Enterprise or other
  source-host app that reads PRs and posts back.
- **Runtime data.** No traces or production call counts. Reach is static.
- **Maturity.** Early-stage software from a very small team, 242 automated tests passing, no external users
  yet. Section 9 includes what ownership would have to look like.

---

## 6. Enterprise readiness

**Where code goes.** Review features run only against a local checkout and are disabled outright in hosted
mode. Parsing, graph, scoring and contract checks need no model and make no network calls. (They are a
transparent heuristic, not a guarantee: if reviewers come to rely on the ranking it is a control you would have
to validate, see section 7.) The one optional exception is Claude notes: when enabled and clicked, the context for the chosen chunks (the changed code, its
callers' call sites, up to 40,000 characters each) goes to the Anthropic API. It is off unless a key is
configured, runs only on a click, and is capped at 8 chunks a run. Routing it through your approved model
gateway needs validating on your side; we have not tested one.

**Security design, as built.**

- Git refs are validated before they reach git, and git is called with list arguments, never a shell.
- Test ids come from the graph, never from a request; the test runner has a 300-second timeout.
- Review worktrees live in a dot folder the ingester never walks into, are capped at five, and are removed with
  their graph.
- Local mode accepts requests only from the local UI's origins by default, because its endpoints run tests
  and write into the repository.
- Repository text sent to Claude is wrapped as data, the system prompt tells the model never to follow
  instructions found in it, the characters that could close the wrapper are escaped, the model has no tools
  and a fixed JSON output schema.
- **Grounding gate.** A note must quote a line that was in the context, within two lines of where it says.
  Otherwise it is dropped and the UI says how many.
- Claude notes never change a score or a bucket. Fixes are shown to the author, not the reviewer.
- A code review of the branch was done before this document, and its findings were fixed. An independent
  security review is the first thing we would expect you to want.

**Observability.** Each Claude run logs model, chunk count, cache hits, refusals, errors, notes, notes
dropped, token counts and latency, and the UI shows token use. Notes are cached by content, so an unchanged
change is never sent twice.

**Open questions we cannot answer from here.** The licence and ownership terms for internal use; who maintains
it inside the company; whether your data classification allows even snippet-level egress to a model API. Each
needs an owner on your side before a pilot.

---

## 7. Who else has to say yes

From the panel, in the order these usually block a pilot.

| Approver | What they object to | What answers it today |
|---|---|---|
| Information security | A tool that runs tests and writes into repositories; code sent to a model API; no independent review; execution surface | The backtest is model-free, no network, read-only, no test execution. The test runner is **not sandboxed** and there is **no independent review** yet: both are blockers for a pilot (section 11). |
| Legal and procurement | Licence, IP ownership, vendor viability, no escrow | Unresolved. Needs your counsel and a written answer from the seller before step 1. |
| Model risk and internal audit | Whether a ranking that steers review attention is a control; reviewer state in a browser is not evidence | The score is a transparent heuristic. If it becomes a control it needs a validation package, change control and a durable attributable record. None exist; the backtest does not make it a control. |
| Data governance | Snippet-level egress to a model API | Claude notes are off unless a key is set, and the gateway path is untested. A hard switch that removes the path is not built yet. |
| Review-platform owner or developer productivity | Another queue to open; unsupported APIs | The PR comment and JSON come first, the UI is optional. No source-host app exists yet. |
| Pilot teams' managers | Reviewer time; the score used to judge people | A capped pilot with a kill criterion. The score is per change, not per person. |
| Staff reviewers | A score they cannot override | Buckets are advice. Checks and flags are the reviewer's own record, and every score shows its factors. |

---

## 8. What it would cost, and what we will not claim

We do not offer a savings estimate. Any figure we wrote would be invented, and your reviewers would see through
it. The pilot measures review time before and after, and measures the risk side directly (the share of reverts
and hotfixes whose culprit was in Must check).

What it costs, as far as we know:

- **Backtest:** one of your engineers for a few days to supply and label the incident list and read the report,
  plus whatever data-handling approval an isolated read-only clone needs (access log, destruction record). The
  "few days" is our estimate and has not been timed on a repository that is not ours; we will time it on a
  public one first.
- **Claude notes, if ever used:** cents per PR in our runs (about $0.006 for three chunks on Haiku 5.5, about
  $0.20 on Opus 5.5), cached by content.
- **Hosting:** a laptop or a VM. No service to run.

---

## 9. The proposal

**Step A: before we ask you for anything (ours to do).** First, compute the baselines (random top 3 and
"largest by lines changed") on the 13 vLLM regressions we already have; if the line-count baseline already
catches most of them, the ranking claim is in trouble and we say so. Then run the frozen protocol below on
Python repositories we did not tune on (Django, pandas, FastAPI), and publish the raw per-incident results. Expect
tens of mined pairs, not hundreds: about 40 pairs can only detect a gap of roughly 19 points over a 50% baseline,
so this is a falsification screen, reported as per-incident rank percentiles with intervals and a paired
comparison against lines-changed, not a proof. Until it exists, the 10-of-13 number is a fit and should be read
as one. The false-note rate of Claude's notes on clean changes is not part of this step; the notes stay off and
unadvertised until it is measured.

**Step 0: offline backtest (2 to 3 weeks, no workflow change).** The protocol, fixed in advance:

| Rule | |
|---|---|
| Frozen | Scoring factors and thresholds committed and their hash shared before your data is touched. No retuning on your history. |
| Isolated | A machine you control, a read-only clone, no network (you verify it), Claude notes not used, no tests executed. |
| Build provenance | We give you the dependency list and a hash of the build before anything is installed. |
| Labels | Your engineer names the culprit commits independently of us. |
| Report | For every incident, where the culprit ranked, **including the misses** (culprits in Skim); Must-check size on pull requests with no incident (the false-alarm side); raw per-change rankings. |
| Baselines | A random top 3, "largest by lines changed", a senior reviewer's own pick if you will provide one, and your current review signal if you have one. |
| Pass | Reported, not thresholded alone: culprit rank percentile with an interval, and a paired comparison against the baselines on the same changes. A company's own incident history is likely under 40 incidents, which cannot separate a 10-point gap from noise, so a pass means "consistently ahead of lines-changed and random, with at most 12 Must-check items on large PRs", and we word the result that way. If it is not ahead of lines-changed, we stop and publish what we found. |
| Language | Start with a Python or TypeScript service. Contract checks are Python only and JS/TS scores are hints. A Java or Kotlin run is a separate measurement of caller recall on a dependency-injection-heavy service, and we do not promise its result. |
| Your cost | An engineer for the incident list and labels, plus your data-handling approvals. Not "nothing else". |

**Step 1: pilot (6 weeks), only if step 0 passes and section 11 is built.** 2 teams, one repository each, 4 to
6 reviewers, a champion, a security contact and a named internal owner. Weeks 1 to 2 install and review, weeks 3
to 4 use on real PRs, weeks 5 to 6 measure. About one hour per reviewer per week, plus install, security
review and the services file from your platform team.

| Metric | Why | Target to continue |
|---|---|---|
| Share of post-merge reverts or hotfixes whose culprit was in Must check | Does ranking work on your code | 60% or more, and above both baselines |
| Median Must-check items per PR | Is the bucket small enough to act on | 12 or fewer on large PRs |
| Review time per PR, before and after | Is attention being redirected | Neutral or better; a rise ends the pilot |
| Claude note acceptance and false-note rate (only if notes are enabled at all) | The number we have not measured | Fewer than 1 in 4 judged wrong |
| Reviewer survey | Adoption | Majority would keep using it |

---

## 10. Objections and answers

| Objection | Answer |
|---|---|
| "We already have an AI code-review bot or internal ranking." | Then the backtest compares against it: give us your current signal and we score both on the same incidents. Flowify's contribution is the dependency view (callers, endpoints, tests in the chain); it can feed your bot as input. |
| "Static call graphs are incomplete." | Yes, and we measured it: roughly half of real calls are missing. We show precision per resolution tier, list unconfirmed callers as "possible", and never let low confidence lower a score. |
| "The AI notes will hallucinate." | Every note must quote a line the model saw, or it is dropped and counted. Notes never move a score. They are opt-in, per click. How often they are wrong on clean code is the number we have not measured and will. |
| "Authors will game the score." | The score is per change, so splitting does not remove a change, and the change's top three are always Must check. Splitting into reviewable parts is also what the "could be split" hint asks for. |
| "Another tool reviewers must open." | The CI comment and the JSON/MCP output work without the UI. The UI is the home screen only for people who want the queue. |
| "Our repository is enormous." | Untested at that scale. The first step is a service-sized repository, and the ingest limits are tunable. |
| "Our code isn't Python." | The graph and score also run on JS, TS, Java and C, with name-based resolution that is noisier and not DI-aware. The contract checks are Python only. A first result on a Python or TypeScript service will not transfer to Spring-heavy Java, and we will not claim it does; a Java run needs its own recall measurement. |
| "Does this replace reviewers?" | No. It does not approve or reject. It reorders attention, and the reviewer's checks and flags are the record. |
| "Who supports it?" | Today, a very small team. That is a real risk and part of what the pilot decides. |

---

## 11. Before any pilot: what does not exist yet

An honest list, so nobody has to find it. Each item is a condition for step 1, not for the backtest.

| Item | Status |
|---|---|
| PR-native output: ranked changes plus the "callers that did not change with this PR" and untested-change lists, in the pull request itself | Partial. The CI comment has the ranked table with reach and test-in-chain. The unchanged-callers list is in the UI only. |
| A hard switch that removes the model path entirely | Not built. Today: off unless a key is set. |
| Sandboxed test runner | Not built. Tests run unsandboxed on the reviewer's machine. |
| Durable, attributable, central review record, with SSO | Not built. Reviewer state is in the browser; `.flowify/review.json` holds only author notes. |
| Source-host app (GitHub Enterprise or equivalent) | Not built. |
| Independent security review, SBOM, signed and reproducible builds | Not done. |
| Licence terms, ownership, a named maintainer, escrow | Unresolved. |
| Java and Kotlin: dependency-injection-aware resolution and a measured recall | Not built. Name-based, noisier. |
| Cross-service edges (HTTP, gRPC, queues, message schemas) | Not built. |
| Held-out results and the false-note rate on clean changes (step A) | Not run. |

---

## 12. A forwardable email (edit freely)

> Subject: A read-only backtest on our last year of reverts
>
> Agent-written PRs are getting bigger, and in a diff every hunk looks alike. Flowify flags the few changed
> functions that other code depends on most and that no test reaches, and shows its reasoning. On 13 real
> regressions in one open-source repo it put the culprit in its top bucket 10 times, but it was tuned on those
> 13, so that proves nothing about our code.
>
> I'd like to test it the fair way: a frozen scoring protocol, an isolated no-network clone of one of our repos,
> our own engineer naming the culprit commits, and a report that shows the misses and false alarms next to
> simple baselines. It needs one engineer for a few days. No model API, no workflow change, and if it doesn't
> hold on our history we stop. Can I get 30 minutes with you and [security contact] to go through the protocol?

---

## 13. A ten-minute demo

Start where reviewers live, and show the UI second.

1. The CI comment on a real PR: ranked changes, reach, test in the chain, the collapsed "why these scores". (2 min)
2. The same data as JSON, the way a bot or an agent would take it. (1 min)
3. Open the queue on a repository with three branches. Open the largest: verdict strip and Must check. Read
   one finding aloud with its evidence lines. (2 min)
4. The "callers not in this change" list: the "did you forget" moment. (1 min)
5. `x` on two items, `f` on one with a note. Edit the code, refresh, show "changed since you checked". (2 min)
6. Author mode: run the tests that reach one change, save the note. (1 min)
7. Only if asked and a key is configured: Claude notes, with the count of dropped notes. (1 min)

---

## Where each number comes from

- Call-graph accuracy, per-tier precision, own-code recall: [accuracy.md](accuracy.md)
- Score factors, calibration table, contract checks, incident history, Claude notes and costs, limits:
  [change-risk.md](change-risk.md)
- Replay and planted-bug harnesses: `benchmarks/regressions/`, `benchmarks/ai_review/`, `benchmarks/accuracy/`
- Deploying and configuring: [README](../README.md), "Deploying the review workflow"
- Repository: [repo link]
