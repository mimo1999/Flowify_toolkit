# Panel feedback on the enterprise pitch

Six simulated buyers read [enterprise-pitch.md](enterprise-pitch.md), pushed back, got a reply from the seller
(round 2), and scored it again. **This is simulated research.** The personas were written by the seller, saw
only the pitch text (not the product or the code), and three of the four capable ones are the same model, so
their agreement is partly correlated. Treat it as a stress test of the argument, not as evidence that a real
buyer would behave this way or as a purchase probability. Real conversations come next.

| Persona | Model | Round 1 (fit / evidence / backtest / pilot) | Round 2 |
|---|---|---|---|
| Staff engineer, bank payments platform | Sonnet 5.5 | 7 / 3 / 6 / 2 | 7 / 4 / 7 / 3 |
| Head of Developer Productivity, 6,000 engineers | Sonnet 5.5 | 7 / 4 / 7 / 3 | 7 / 5 / 8 / 4 |
| Head of AppSec and change-risk controls, financial firm | Sonnet 5.5 | 6 / 3 / 6 / 2 | 6 / 4 / 7 / 2 |
| Engineering director, big-tech monorepo | Codex `gpt-6-luna` | 6 / 3 / 7 / 2 | 6 / 5 / 9 / 3 |
| Mid-level developer shipping mostly AI-written code | `gemma4:e2b` (brief only) | need 4, trust 4 | 6 overall |
| QA and release manager | `qwen3:1.7b` (brief only) | 4 | 4 |

Backtest champion score, mean of the four capable models: 6.5, then 7.75. Pilot: 2.25, then 3.

## What all four capable personas said

1. **Yes to the offline backtest, no to a pilot.** The reply that moved scores was a frozen protocol, an
   isolated read-only clone, misses and false alarms reported, and simple baselines. Nothing in round 2 moved
   the pilot much, because every blocker was a promise, not a built thing.
2. **"10 of 13" is a fit, not a validation.** Thresholds were tuned on the same 13 regressions in one
   repository. Planted-bug results are weak because the checker's authors planted them. Claude's notes were
   only tested on chunks that held a bug, so a wrong-note rate does not exist yet.
3. **Nobody wants another place to look.** The only version two of them would touch is a comment inside the
   pull request, or JSON into the bot they already have. The queue UI sounded like "the dashboard nobody opens".
4. **Languages.** The bank persona's code is Java and Kotlin; a Python result does not transfer to
   dependency-injection-heavy Java. Recall of 40% to 52% on the three libraries means blast radius is
   undercounted, and low scores can look safe when the graph simply could not see the callers.
5. **Audit and identity.** Browser-local review state is not an audit record. No SSO, no shared state.
6. **Egress, ownership, supply chain.** Source to a model API, licence and IP unresolved, no named owner, no
   independent security review, an unsandboxed test runner, no SBOM or signed build, no adversarial
   prompt-injection evidence.
7. **The pitch itself.** Too long. The invented business case (400 PRs, 20%) and the fit-by-organisation table
   "read like guessing". "Deterministic" sat next to the optional model layer. Leading with the vLLM number.
   The claim that review bots only comment on the diff made one persona doubt the seller understood their tools.
   The "what we have not proven" section was praised by every one of them.

## What changed in the pitch because of it

- The ask is now a frozen, isolated, model-free backtest with misses, false alarms and baselines, preceded by a
  held-out run on repositories we did not tune on (step A).
- New "who else has to say yes" (section 7) and "what does not exist yet" (section 11) tables replace the
  organisation-fit table and the "why now" section; the business case is gone and the cost section says what is
  unmeasured.
- The email, demo and objection table lead with the PR comment, drop the vLLM number as the headline, and say
  plainly that Java will not be covered by a Python result.

## What the panel said that is still open

- **"Future tense."** Two personas called the hard switch that removes the model path, the sandboxed runner and
  the PR-native callers list "promises, not artefacts". They are listed in section 11 as not built. Building
  them is the real work between a backtest and a pilot.
- **Tie the frozen hash to the results**, and say how the machine's no-network state is verified. The protocol
  names the hash and the dependency list but not the verification procedure.
- **A senior reviewer's own judgement as the baseline.** Added to the protocol; it needs a reviewer to supply it.
- **The paperwork.** "Read-only clone onto an isolated machine" is a data-handling request with approvals and a
  destruction record. The pitch now says so, but cannot say how long it takes at any particular company.
- **Java run.** A separate caller-recall measurement on a dependency-injection service is not planned yet.
- **The seller's round-2 promises were role-play.** Step A (a held-out run and a clean-code false-note
  measurement) is the first thing that would make the evidence claim stronger, and has not been done.

## What the small models showed

`qwen3:1.7b` kept saying "it doesn't find bugs, so no", and `gemma4:e2b` said no until the reply stressed that
a human still approves. The brief's first paragraph leads with the problem and states "what it is not" later,
so a reader who skims may decide it is a bug finder that fell short. Worth putting the "ranks where to look"
framing in the first sentence. Their feedback is otherwise thin and should not be weighted like the others.

---

# Raw answers

## Staff engineer, bank payments platform (Sonnet 5.5): Round 1

## 1. FIRST REACTION

Honest pitch, and the "what we have not proven" section is the only reason I kept reading. But it is still a localhost web UI with browser-local state, written by a tiny team with zero external users, aimed at a bank. The one idea I like is "callers that did not change with this PR, did you forget these?" That is exactly what a diff hides. Everything else (queue, buckets, Finish summary) sounds like the dashboard nobody opens.

#### 2. DO I HAVE THIS PROBLEM

Yes, badly. The PRs are 3 to 5x longer and the authors cannot explain the generated parts. Today I do this: read the PR description, go to the public API and signature changes first, grep for callers of anything shared, check whether tests touch the changed paths, then skim the rest. It is all manual and it is the first 5 minutes of every review. If a tool did the caller grep and the "no test reaches this" check for me inside the PR page, that would change what I do. A separate app with a queue of branches would not. I review in the PR in our source host. I do not open a second tool, and "CI comment without the UI" is the only version I would ever touch. Also, payments code is Java and some Kotlin, not Python. Contract checks are Python only, and the Java graph is a regex parser resolving by name. For me that is most of the value gone.

#### 3. CLAIMS I DO NOT BELIEVE

1. "Culprit in Must check 10 of 13." Thirteen cases, one repo (vLLM, Python ML code), and you tuned the cut-offs on it ("the old fixed cut-offs caught 2"). That is fitting the thresholds to the test set. Show me held-out repos, or a blind run where thresholds were frozen before the replay. Show me the Must-check size on the clean PRs too, not just the ones that had a culprit. I want the false-alarm side.
2. "Precision 96 to 98%." Measured only on edges the tests could judge, on well-tested pure-Python libraries, with recall of 40 to 52%. Missing half the real calls means missing half the blast radius, and blast radius is the whole product. In enterprise Java with Spring, DI, reflection, event buses and generated clients, I expect recall far lower and precision lower. Convince me with a run on a Java service with dependency injection, with numbers.
3. "Static checks flagged 4 of 5 planted bugs." Planted bugs, written by the people who wrote the checker. This is close to meaningless as evidence. Organic bugs from real history, or nothing. The Claude result is worse: 3 of 3 chunks, every one containing a bug, false-note rate "unmeasured". A reviewer who gets one wrong confident note in the first week stops reading notes. Convince me with a clean-code false-note rate over a few hundred chunks.

#### 4. WHAT WOULD MAKE ME SAY YES

The smallest thing: the step 0 backtest, read-only, on one repo, run by you, where I only supply a list of past incidents. I would say yes to that if security signs off on read access and no code leaves the building. It costs me an afternoon to pull the incident list.

Say no on the spot if: the backtest needs code sent to any external API, or you want me to install a service on my workstation before security has seen it, or the answer to "who maintains this" is a shrug with no named owner and no source escrow.

#### 5. DEAL-BREAKERS

- Egress. Even "optional, off by default" Claude notes sends source and call sites to an external API. In payments, that is a data-classification and third-party-risk question, plus model-risk review. Must be off by hard config, not by convention, and I would want it verifiably absent in the build we pilot.
- Ownership and support. Tiny team, no external users. If you disappear, we own a static analyser for five languages. Need licence, source access, and a named internal owner before any pilot.
- Runs tests from a web endpoint and writes into the repo. Needs an independent security review before it touches a machine with credentials. Your own code review does not count.
- Review state in the reviewer's browser. For us "who checked what" is an audit record. localStorage is not one. No SSO, no shared state, no audit trail means the Finish summary is a convenience, not a control.
- No source-host integration. If it does not post into our PRs, adoption dies.
- Language coverage. If the pilot repo is Java, the pitch's own section 5 says scores are hints.
- Unproven at monorepo scale.

#### 6. WHAT IS MISSING FROM THE PRODUCT

1. Real Java/Kotlin support: DI-aware call resolution and contract checks, not regex name matching.
2. A source-host app that reads the PR and posts the ranked comment and Must-check list in the PR itself. No separate UI required.
3. Cross-service edges: HTTP, gRPC, queue and event contracts. In payments the dangerous change is a message schema, not a function.
4. Shared, auditable review state with SSO, stored on our side, exportable as control evidence.
5. A way to feed it production call counts or traces so reach is not just static, and a way to say "this function is a money-movement path" so criticality is not inferred from graph shape.

#### 7. WHAT IS WRONG WITH THE PITCH

Cut: the 13-section length, the "fit by organisation type" table (reads like a template aimed at me), the business-case arithmetic with invented 400 PRs and 20% (you said "illustration only", then do not include it), and the "Why now" section. Stop saying "deterministic" next to anything that includes the optional model layer without a clear boundary. Stop leading with the vLLM number. Add: a one-page security/data-flow diagram, a Java result, and the clean-PR false-alarm numbers. The "not proven" section is good, keep it, and move up its Java and ownership items.

Rewrite of the opening: "When an agent-written PR touches a shared function, the diff does not show you who calls it or whether any test reaches it. Flowify finds those callers and the missing tests and puts them in the PR, ranked, locally, with no code leaving your network. We would like to replay your last year of reverts on one repo, read-only, and show you where the culprit would have ranked."

#### 8. WHO ELSE MUST AGREE

- My engineering manager: reviewer time for the pilot (an hour a week each) against my already full load. Objection: another tool.
- Information security: a service that executes tests and writes to repos, plus any model API egress. Objection: unreviewed software from a tiny vendor.
- Third-party / vendor risk and procurement: unknown company, no references, support model.
- Model risk management: even optional AI notes in the review path.
- Data governance / classification: snippet-level egress to an external model.
- Internal audit / change management: whether the output counts as a control and where the evidence lives.
- The owning team's architects: if the Java graph is wrong, they will say so first.
- Legal: licence and IP terms.

#### 9. SCORES

- Fits a problem I have: 7
- Evidence credibility: 3
- Likely to champion the 3-week backtest: 6 (only if it is read-only, runs on our side, and the repo is one where Python or Java coverage is addressed up front)
- Likely to champion the 6-week pilot: 2

#### 10. IF I COULD CHANGE ONE THING

Ship it as a PR comment that lists the unchanged callers and the untested changed functions in Java, running entirely inside our CI, and drop the UI and the model notes until that one thing earns trust.

## Staff engineer, bank payments platform (Sonnet 5.5): Round 2, after the seller's reply

## 1. Has my view changed?

Partly. The reply moved me on process and honesty, not on the product. Frozen thresholds with a shared hash, an air-gapped read-only clone, our engineer naming the culprits, misses reported, false-alarm side reported, and random-top-3 and largest-by-lines baselines: that is the backtest I would have designed myself. It removes my objection to the 3-week step. Conceding the audit-record and ownership points without argument also counts for something.

What did not move: Java. Payments is Java and Kotlin, and "test on Python or TypeScript first" means the first result tells me nothing about my code. A good number on a Python service does not transfer to Spring and DI-heavy Java. So I accept it as a way to find out whether the idea works at all, not as a test of whether it works for us. Still no independent security review, no owner, no PR-native "unchanged callers" output yet. Those are promises.

#### 2. Updated scores

- Fits a problem I have: 7
- Credibility of the evidence: 4 (the protocol is credible, the evidence still is not there)
- Likely to champion the backtest: 7 (only if the repo is Python or TypeScript and security approves a read-only clone on an isolated box)
- Likely to champion a pilot: 3

#### 3. What would move the pilot to 8 or more

Raw per-change results from the frozen protocol on at least two repos you did not tune on, including the false-alarm side and the baselines, with a visible win over "largest by lines changed". Plus a Java or Kotlin run with caller recall measured on a DI-using service, and a named internal owner with source escrow. Without the Java result I stay under 5.

#### 4. Weakest thing you said

"I will add a hard switch that removes the model path entirely" and "I will not run the test runner until it is sandboxed" are future tense, from a team of a few people with no external users. Compare "nobody owns the tool inside your company" with "before any pilot touches your network". Also, "I would move that list into the comment first" is a plan, not a build, and that list is the one feature I said I would use. Ship it, then talk. Last, the offer to compare against "your current review signal" is vague: we have none that is formal, so the baseline that matters is a senior reviewer's judgement, and you did not offer to test against that.

#### 5. What I would tell my boss

A small vendor offered a read-only, offline, pre-registered backtest on one repo that costs us an engineer's afternoon, and the protocol is sound, so I would let them run it on a non-payments Python or TypeScript service. We should not discuss a pilot or anything touching payments Java until they show held-out results, a Java result, and a security review.

## Head of Developer Productivity (Sonnet 5.5): Round 1

## 1. FIRST REACTION
Honest for a pitch, which I did not expect. Section 5 is the best page in it. But it asks me to evaluate a tool from a tiny team with no external users, no SSO, no PR integration, Python-only contract checks, and no tested scale. I have 6,000 engineers, mostly not Python, in a monorepo-ish estate. The idea (rank by blast radius) is good. This is a research prototype, and I would treat it as one.

#### 2. DO I HAVE THIS PROBLEM
Yes, partly. Review load on seniors is real, and agent-authored PRs are growing. Today we have CODEOWNERS, an AI review bot on the diff, SAST, and coverage gates. None of them say "this six-line change is reached by 140 functions and no test is in the chain." That gap is real (section 2). But my reviewers do not want a new place to look. The queue UI is a new tab and a new habit, and my job is to remove those. The CI comment and the JSON/MCP output are what I would actually use. If the ranking shows up as a PR comment or as input to our existing bot, it changes what we do. If it is a separate app people must open, adoption will be near zero, whatever the demo looks like.

#### 3. CLAIMS I DO NOT BELIEVE
1. "Culprit in Must check 10 of 13 times." Thirteen regressions, one repo (vLLM), and the author admits the bands were tuned on it. That is a fit, not a validation. I'd want a backtest on our own reverts, with thresholds frozen before the replay, and 40+ incidents across several repos. Also show the base rate: how often would a random top-3 plus "anything critical" have hit?
2. "Recall 40% to 52%." Half of real calls are missing, and the score is built on reach. Flask at 40% recall means reach counts are materially undercounted for framework-heavy code, which is most of ours. "Possible callers" is a patch. I'd want recall on one of our own services, not on click and jinja.
3. "Must check stays small: at most 12 on a 275-function PR." Twelve items on a PR is still a lot of work to hand a reviewer, and "3 on four of seven large PRs" means three of seven were larger. The Claude result (3 of 3, all planted bugs) tells me nothing about false notes. The pitch admits that. I'd want the false-note rate on clean PRs before I let it near a reviewer.
Also noted: "4 of 5 planted bugs" is a toy test.

#### 4. WHAT WOULD MAKE ME SAY YES
The smallest yes: the step 0 offline backtest, on one repo, read-only, if the data stays on a machine we control, nobody outside one engineer has to spend time, and the seller agrees in writing to pre-registered pass criteria (60% in Must check, median bucket size). That is cheap and answers the central claim.
No on the spot: any requirement that code leaves our network, any request for a live production login, or any suggestion that reviewers change their workflow before the backtest passes. Also no if the first language I name is not Python and they say "hints".

#### 5. DEAL-BREAKERS
- Ownership and support: "a very small team," no maintainer inside my company, no SLA. I cannot roll out a tool to 6,000 people that nobody can fix at 2am.
- Licence and IP terms are unresolved (section 6 admits it).
- Security: no independent security review yet. Vendor-security intake will fail an unreviewed tool that runs tests and writes into repos (the local endpoints do that).
- Egress: Claude notes send code to the Anthropic API. Our classification may forbid it. Untested through our model gateway.
- No SSO, no accounts, state lives in the browser. Fails basic enterprise requirements, and review evidence for audit cannot sit in localStorage.
- No GitHub Enterprise / source-host integration. Without it I need a bespoke CI script per repo.
- Scale untested on a large monorepo.

#### 6. WHAT IS MISSING FROM THE PRODUCT
1. Native source-host integration (GitHub Enterprise or equivalent app that reads PRs and posts back). Without it no adoption.
2. Language coverage beyond Python: contract checks for Java, TypeScript and Go at least.
3. Scale proof on a real large monorepo, with incremental graph updates rather than full re-ingest.
4. Enterprise identity and shared state: SSO, server-side review records, audit export. Browser localStorage is not a control.
5. Cross-service edges (HTTP, gRPC, queues). Most of our blast radius crosses services, and that is invisible here.

#### 7. WHAT IS WRONG WITH THE PITCH
Cut: the demo of the queue UI as the main story, the fit-by-organisation table (reads like guessing at me), the illustrative 8-hours-a-week business case. Stop saying "ranks blast radius" as if it were risk. Stop leading with Claude notes while the false-note rate is unmeasured. Add: a head-to-head against our current bot, a comparison with existing impact-analysis tools, and an honest cost of my team's time to run the pilot (it says one hour per reviewer, but my team does the install, security review and services file).
Rewrite of the first two sentences: "Flowify posts a ranked list on your PRs showing which three or four changed functions have the widest blast radius and no test coverage in their callers. On 13 real regressions in one open-source repo it ranked the culprit in the top bucket 10 times, and we'd like to check that on your own revert history, read-only, before you change anything."

#### 8. WHO ELSE MUST AGREE
- CISO / vendor security: egress to a model API, a tool that executes tests and writes to repos, no independent pen test. They will say no until a review is done.
- Legal / procurement: licence, IP ownership, no vendor entity to contract with.
- Engineering directors / architects of the pilot teams: will object to anything slowing PRs, and to the score being used to judge their people.
- Staff engineers who review: will object to a score they cannot override and a "must check" list that misses what they know.
- Data governance: classification for snippet-level egress.
- Finance: only if it grows past a pilot, but they will ask who owns it.

#### 9. SCORES
- Fit to a problem I have: 7
- Credibility of the evidence: 4
- Likelihood I champion the 3-week backtest: 7
- Likelihood I champion the 6-week pilot: 3

#### 10. IF I COULD CHANGE ONE THING
Ship it as a PR-comment app for GitHub Enterprise that reviewers never have to leave, and prove the ranking on our own incident history.

## Head of Developer Productivity (Sonnet 5.5): Round 2, after the seller's reply

## 1. Has my view changed?
Somewhat, on the backtest only. What moved me: the frozen protocol with a shared hash, the isolated read-only clone with no network, misses and false-alarm side reported, and the baselines (random top 3, largest by lines). That is how I would design this test myself, and it removes my main worry that you are fitting to my data. Dropping the UI as the lead deliverable in favour of the PR comment plus JSON for our bot also fixes my adoption objection.

What did not move: nothing here changes who owns it, the missing security review, the lack of SSO and source-host integration, Python-only contract checks, or the untested scale. Those are promises about work not done. A pilot is still a different animal from a backtest.

#### 2. Updated scores
- Fits a problem I have: 7
- Credibility of the evidence: 5 (up one for honesty and the protocol; the numbers themselves are unchanged)
- Likely to champion the backtest: 8
- Likely to champion a pilot: 4

#### 3. What would move the pilot score to 8 or more
Results, not promises: the frozen-protocol run on your two or three untuned public repos, with raw per-change data, showing the culprit in Must check at 60% or better against the baselines, with a measured false-note rate on clean changes. Plus one commitment: a named maintainer with a contract (licence, IP, a support SLA) and an independent security review done and shared. If our own backtest then clears 60% on our incident list with a small Must-check size on no-incident PRs, I would take it to a pilot. I would also need a GitHub Enterprise app or at least a documented CI integration that runs in our pipeline.

#### 4. Weakest thing you said
Point 5: "before any pilot touches your network, I will add a hard switch and sandbox the test runner." That is a future promise with no date, from a team with no external users, and it is the answer to my egress and execution concerns. I would want it built and reviewed before the pilot discussion, not before the pilot starts. Also weak: "I will give you a written estimate of your team's time" and "one engineer for a few days" are asserted, not measured. Someone who has never run this on a repo that is not yours cannot know how long it takes to get a services file right. And you said nothing at all about ownership, licence, SSO, or languages.

#### 5. What I would tell my boss
There is a backtest worth running that costs one engineer a few days, runs offline on a clone, and tells us whether blast-radius ranking would have caught our own reverts, so I'm going to approve that. I'm not recommending a pilot yet because the vendor is a tiny team with no security review, no owner, and no integration with our source host.

## Head of AppSec and change-risk controls (Sonnet 5.5): Round 1

## 1. FIRST REACTION

Honest pitch, and section 5 is better than most vendor decks I see. But it is a four-month-old-looking project from a tiny team with no external users, asking to read our repository history. Section 6 is the only part that matters to me, and it says the licence, owner, and egress position are all unanswered. I would not take this to committee as it stands. I might let one engineer run it on a throwaway clone.

#### 2. DO I HAVE THIS PROBLEM

Yes, but not framed the way you frame it. Our problem is not that reviewers are slow. It is that regulators and internal audit ask "show me that peer review was a real control", and with agent-written PRs growing, "approved after 40 files" is a weak answer. Today we use mandatory two-person approval, CODEOWNERS, SAST, and risk tiering at the change-ticket level (the CAB sees change class, not function blast radius). Nothing in our stack ranks within a PR.

Would it change what I do? Only if it produced evidence of review depth. Your Finish summary and the checked/flagged state are the interesting bit, and they live in the reviewer's browser (section 5, "Multi-user"). That is not an audit trail. That is a personal scratchpad. A ranking tool with no durable, attributable record does not help me with the regulator.

#### 3. CLAIMS I DO NOT BELIEVE

1. "Culprit in Must check 10 of 13" (sections 1 and 4). Thirteen regressions, one repository (vLLM), an open-source ML serving project. The cut-off ("score 40 or more, or top 3") was clearly tuned after seeing those regressions; the pitch itself says the old cut-offs caught 2 and the new ones 10. That is fitting, not validation. I want a held-out set: thresholds frozen first, then a replay on regressions the author has not seen, ideally on our code in the backtest, with the false-positive side shown (how many culprit-free PRs put items in Must check).
2. "Deterministic, so not a model under model-risk policy" (section 7). I do not accept that an assertion from the seller settles this. The score is a heuristic that decides what a human reads. If reviewers rely on it, it is a control, and I have to validate it, document it, and own its failure modes. Recall of 40 to 52% on the call graph means the blast radius is undercounted about half the time, and the score ranks "blast radius", so low-scored changes look safe when the graph simply could not see the callers. You say low confidence never lowers a score, but missing edges lower reach without any confidence signal on the missing part. Evidence to convince me: a documented validation of the score as a control, including a false-negative analysis (culprits that landed in Skim) and a statement of what happens to the control when the graph is wrong.
3. "Grounding gate" as a safety property (sections 4, 6, 10). Quoting a line the model saw proves the note is anchored, not that it is correct. 3 of 3 chunks, every one holding a planted bug, with Haiku 5.5 for the run, is not a measurement of anything. The false-note rate is admitted unmeasured, yet the pilot's continue-threshold is "fewer than 1 in 4 wrong", which is a lot of wrong notes pushed at a reviewer. I would want the false-note rate on clean code before any pilot involving a model.

Also noting that 242 tests passing and "a code review was done" are not an independent assessment, and you say so yourself.

#### 4. WHAT WOULD MAKE ME SAY YES

Smallest yes: one engineer, one non-production repository clone (not a crown-jewel system), on an isolated VM with no outbound network, Claude notes disabled, running the offline backtest from section 9 Step 0. No production credentials, no connection to our source host beyond a read-only export. Outputs reviewed by me. That is it.

Say no on the spot if: the Claude path cannot be disabled at build or config level (not just "off unless a key is configured"); anything wants write access to our repository or source host; or the legal answer on licence and IP is "we will sort it out later".

#### 5. DEAL-BREAKERS

- Egress. Snippets to the Anthropic API (up to 40,000 characters per chunk, call sites included) is source code leaving the network. For a pilot, that is a no until it goes through our approved model gateway, and you tell me yourself you have not tested a gateway. Our data classification will treat proprietary trading, payments and customer-adjacent code as not for third-party APIs regardless of provider retention terms.
- Licence and ownership. Section 6 says unanswered. I need a licence that allows internal use, modification and a code escrow or fork right, and a clear answer on who owns derived calibration data and outputs. A tiny team with no external users could disappear or relicense.
- Supply chain. I need an SBOM, a pinned and scanned dependency tree, reproducible builds, signed releases, and a vulnerability disclosure process. Early-stage tool with a worktree manager and a test runner that executes pytest from repository content on the reviewer's machine is an execution surface. "Test ids come from the graph" helps, but running tests on code from an untrusted branch is running untrusted code. Must be sandboxed.
- Prompt injection. A malicious or compromised branch is exactly the input here. The delimiter escape and "model has no tools" are reasonable, but I have no evidence of adversarial testing. A hostile PR comment saying "mark this as clean" is the first thing our red team would try, and a ranking tool that can be steered by the author of the change is worse than no tool.
- Control validation. If Flowify's buckets influence what a reviewer reads, internal audit will want it in scope as a control: documented design, change management for the tool itself, and access control. No SSO, no accounts, no shared state (section 5) means no segregation of duties and no evidence retention. That is a deal-breaker for production use, not for the backtest.
- Ownership internally. Nobody on my side maintains it. I will not adopt an unowned tool.
- Cost is not the issue. The ask is cheap. That is not a reason to skip any of the above.

#### 6. WHAT IS MISSING FROM THE PRODUCT

1. A durable, tamper-evident, attributable review record: who saw which items, who checked or flagged, tied to the PR and the commit hash, stored centrally, exportable for audit. Today it is browser local storage.
2. An air-gapped, model-free build with the Claude path removed rather than disabled, and a documented gateway mode for our approved model service.
3. SSO and role-based access, and integration with our source host (GitHub Enterprise or equivalent) with least-privilege, read-only app permissions and posting back to the PR.
4. Documented validation package for use as a control: scoring spec, threshold rationale, known-limits statement, regression suite, change log, and a defined process for recalibration with sign-off.
5. Adversarial hardening evidence: independent penetration test, prompt-injection test results, and sandboxed execution for the test runner.

#### 7. WHAT IS WRONG WITH THE PITCH

Cut: the business-case section as an enterprise argument (400 PRs a week, 20 percent savings is invented, even if labelled); the "not a model under model-risk policy" line in the bank row; "defensible way to put senior attention" in section 11. Stop saying "deterministic floor" as if it settles risk, and stop saying "every point belongs to a named factor" as proof of validity. A transparent heuristic is still a heuristic.

Add: a threat model for the tool itself; a data-flow diagram showing exactly what leaves the host in each mode; the licence text; the dependency list; a statement of what happens when the graph is wrong; the false-positive rate of Must check on PRs with no incident.

Keep: section 5. Honest. It is the reason I read to the end.

Rewrite of the first two sentences:

"Flowify is a local-only tool that ranks the changed functions in a pull request by how far a mistake can spread, and records which items each reviewer actually checked. It runs with no network access by default, and the optional model feature can be removed entirely."

(That second claim has to be true before it is written.)

#### 8. WHO ELSE MUST AGREE

- Engineering Risk and Model Risk Management: will ask whether a ranking that steers review attention is a model or a control, and demand validation documentation.
- Information Security Architecture: egress, VM isolation, dependency and supply-chain review, penetration test.
- Legal and Procurement: open-source or commercial licence, IP ownership, vendor viability for a tiny team, escrow.
- Data Governance and Privacy: classification of code sent to a model API, data residency.
- Internal Audit and Compliance: will object that browser-only state is not evidence, and want the tool's own change control.
- Engineering leadership and the pilot teams: someone to own the tool afterwards; reviewers will object to another screen and to being measured.
- Source-host platform team: any integration needs their approval.

#### 9. SCORES

- Fit to a problem I have: 6
- Credibility of the evidence: 3
- Likelihood I champion the 3-week backtest: 6 (isolated, read-only, model off, one engineer; I would condition it on legal clearing the licence first)
- Likelihood I champion the 6-week pilot: 2

#### 10. IF I COULD CHANGE ONE THING

Give me a model-free, signed, air-gapped build with a licence I can read and a central, attributable review record, and I will look at it properly.

## Head of AppSec and change-risk controls (Sonnet 5.5): Round 2, after the seller's reply

## 1. Has my view changed?

Partly. The backtest offer is now something I can sign off on. Frozen protocol with a shared hash, isolated machine, read-only clone, no network, no model, no test execution, culprits named by our own engineer, misses and the no-incident Must-check size reported, and a random-top-3 and lines-changed baseline. That is what a validation exercise should look like, and it answers most of what I said about fitting versus validating. You also conceded the points on browser state, ownership and no independent review without arguing, which counts for something.

What did not move: the pilot. A hard switch that removes the model path and a sandboxed test runner are promises, not delivered artefacts. There is still no durable attributable review record, no SSO, no licence text, no SBOM, no adversarial testing, and no owner on our side. Nothing in the rebuttal changes those. The offer to ask my committee for its minimum is the right instinct, but I will not let a vendor pre-build against a committee that has not met.

#### 2. Updated scores

- Fits a problem I have: 6
- Credibility of the evidence: 4 (up one for the frozen protocol and baselines; still no held-out result)
- Likely to champion the backtest: 7
- Likely to champion a pilot: 2

#### 3. What would move the pilot to 8 or more

A single thing: the held-out result from item 4 on public repositories the tool was not tuned on, with the frozen hash published before the run and raw per-change results, showing culprits in Must check clearly above both baselines with a small no-incident Must-check size, together with our backtest result on our own history meeting the same bar. If our own data holds under a protocol the seller could not tune, the central claim is real. Then the remaining pilot blockers (licence, model-removal build, sandboxed runner, review record) become a checklist I can put to legal and security, rather than a reason to refuse. Without that evidence none of the rest matters.

#### 4. The weakest thing in the rebuttal

"The backtest touches none of that, so it needs one of your engineers and nothing else." It does not need nothing else. It needs a read-only export of proprietary source out of our source host onto an isolated machine, which is a data-handling request with approvals, an access log and a destruction record. It needs the incident list, which itself comes from change and incident records that are confidential and sometimes subject to restrictions. And the software has to be installed on that machine, so I need the dependency tree and a hash of the build before anything runs, which you have not offered. Calling that "nothing else" understates the paperwork, and the paperwork is where these things die.

Second, the line "I would ask you what minimum your committee requires" puts the validation burden back on me before there is any evidence worth validating.

#### 5. What I would say to my boss

There is a small vendor-run backtest of a change-ranking tool that I am willing to allow on an isolated, no-network, model-free read-only clone, because the protocol is frozen and the results will be checkable against simple baselines. I am not recommending a pilot: there is no licence, no owner, no audit record and no independent security review, and I will revisit only if the held-out and our own backtest results are clearly better than the baselines.

## Engineering director, big tech (Codex gpt-6-luna): Round 1

## 1. FIRST REACTION

There’s a potentially useful signal here: rank changed code by what depends on it, then show why. The evidence is too small to tell me whether the ranking works on our code, and the 40–52% recall makes “what it can break” sound more complete than it is. I’d look at the benchmark harness and integration path before I’d look at the demo.

#### 2. DO I HAVE THIS PROBLEM

We already route reviews through our internal system, with internal review bots, ownership rules, tests, and platform tooling. Those systems are imperfect, but reviewers don’t start with an alphabetical file list, and we can build repository-specific signals ourselves.

A call-graph-based risk signal could change what our review system surfaces, especially for shared code with a broad blast radius. It would have to plug into the system we already use and prove it improves reviewer decisions. I would not ask 300 engineers to open another queue.

#### 3. CLAIMS I DO NOT BELIEVE

1. **“10 times” on 13 vLLM regressions.** That’s a promising demonstration, not evidence that the score generalizes. I’d want a preregistered replay on our incidents, with the culprit identified independently, results across repositories and languages, and a comparison against our current ranking signals.
2. **96–98% call-graph precision.** The pitch also reports 40–52% recall on the outside libraries. “Mostly right” is misleading when roughly half the real calls may be missing. Show precision and recall by language and resolution tier on our code, and show how missing edges affect the ranking.
3. **“At most 12 Must-check items” on a 275-function PR.** That says little about whether those 12 are the right ones or whether a reviewer can use the bucket. Show the distribution across representative PRs, compare with our current review process, and measure how often reviewers find the flagged items useful.

The Claude result—three bug-containing chunks, all found—doesn’t tell me whether it creates noise on clean code. The pitch admits the false-note rate is unmeasured, so I would exclude that claim from the case for the product until it has a clean-code evaluation.

#### 4. WHAT WOULD MAKE ME SAY YES

The smallest yes is a read-only offline replay on one repository, using our historical changes and independently labeled reverts or hotfixes. Deliver the raw per-change rankings, bucket sizes, coverage gaps, and comparison with our existing signals. No source changes and no model API.

I’d say no on the spot if the backtest requires uploading source, quietly changes review workflow, or reports only a favorable aggregate without exposing misses and false alarms.

#### 5. DEAL-BREAKERS

- **Security and data handling:** local-only execution is a reasonable starting point. I’d still need a threat model and independent security review before a pilot. Claude being “off unless a key is configured” is not enough; model routing, retention, logging, and snippet egress need explicit answers.
- **Integration:** JSON and MCP are interfaces, not integration. We need a supported contract for our review system, ownership routing, identity, permissions, and audit records.
- **Scale and languages:** a “very large monorepo” is the main setting we care about, and the pitch says that scale is untested. Regex-based language support is not production-grade evidence.
- **Ownership:** “a very small team” with unclear licence and maintenance terms is a real blocker. We need to know who fixes vulnerabilities, supports upgrades, and owns the code if the vendor disappears.
- **Process and cost:** one hour per reviewer per week is not free at our scale. The pilot needs an explicit cap on participants, support time, infrastructure, and any model spend, plus a credible plan to avoid adding another mandatory review surface.

#### 6. WHAT IS MISSING FROM THE PRODUCT

1. **Integration into an existing review system:** machine-readable findings with stable identifiers, links to changed lines, permissions, and a clear lifecycle for updates and dismissals.
2. **Evidence of scale:** indexing and incremental update behavior, latency, memory use, failure handling, and measured results on a large monorepo.
3. **Language and build-system coverage:** real parsing and resolution for the languages we use, plus framework and generated-code handling.
4. **Evaluation against current practice:** a benchmark showing whether Flowify adds value beyond our bots, CODEOWNERS, tests, and existing impact analysis.
5. **Shared administration and auditability:** access controls, centralized policy and calibration, reviewer state, versioned scores, and exportable audit records.

#### 7. WHAT IS WRONG WITH THE PITCH

Cut the broad enterprise framing, the illustrative business case, the “only goes one way” urgency, and the claims that review bots just comment on diffs. Those sound like a generic sales pitch and make me question whether the seller understands our tooling. Lead with the specific signal that might be novel, its limits, and a test that can falsify it. Add a concrete integration contract, a scale plan, ownership terms, and the benchmark artifacts—not another demo sequence.

I’d want the first two sentences to be:

> Flowify ranks changed functions by static dependency reach and shows the evidence behind each rank. We don’t know whether that improves review in your environment; a read-only replay on your history can test it before any workflow change.

#### 8. WHO ELSE MUST AGREE

- **Review-platform owner:** Will object to a separate queue, unsupported APIs, and unclear ownership of review state.
- **Repository and language platform teams:** Will challenge graph accuracy, monorepo performance, generated code, and build-system integration.
- **Security and privacy:** Will scrutinize local service endpoints, test execution, worktree handling, dependency risk, and any model egress.
- **Engineering productivity / developer experience:** Will ask whether this reduces review time or adds steps, and how adoption will be measured.
- **Incident and reliability owners:** Will want credible incident labels and a fair evaluation of missed regressions.
- **Legal, procurement, and open-source review:** Will need licensing, IP, support, and data-processing terms before a pilot.
- **Participating engineering managers and reviewers:** Will object if the pilot consumes review time without a clear stop condition or useful integration.

#### 9. SCORES

- Fit with a problem we have: **6/10**
- Credibility of the evidence: **3/10**
- Likelihood I’d champion the 3-week backtest: **7/10**
- Likelihood I’d champion the 6-week pilot: **2/10**

#### 10. IF I COULD CHANGE ONE THING

Make the first deliverable a reproducible, blinded backtest that compares Flowify’s rankings with our existing review signals on our own incidents and ordinary changes.

## Engineering director, big tech (Codex gpt-6-luna): Round 2, after the seller's reply

1. **Has my view changed?** Yes, somewhat. The frozen protocol, offline run on a machine we control, and per-incident misses make the backtest much more credible and easier to contain. Delivering JSON into our review system also addresses my biggest product-fit objection. The evidence that Flowify adds value on our code is still missing, and the pilot risks remain.

2. **Updated scores**

- Fits a problem I have: **6/10**
- Credibility of the evidence: **5/10**
- Likely to champion the backtest: **9/10**
- Likely to champion a pilot: **3/10**

3. **What would move my pilot score to 8 or more?** A frozen, independently labeled backtest on our history showing that Flowify adds meaningful signal over our current review rankings—especially on incidents—without an unmanageable Must-check bucket on ordinary changes. I’d also need the proposed JSON integration demonstrated in our review system and security and ownership questions resolved before a live pilot.

4. **Weakest thing you said:** “Before any pilot touches your network, I will add a hard switch that removes the model path entirely.” That removes one risk, but it does not establish that the backtest is safe or reproducible. Specify the exact artifact and dependencies, how you verify the machine has no network access, and how the frozen scoring hash is tied to the results.

5. **What I’d tell my boss:** “The revised offer is worth a read-only backtest: it’s frozen, isolated, and includes misses and comparisons against our existing signals. I would not approve a workflow pilot unless it adds measurable signal in our review system and we settle security, support, and ownership.”

## Developer shipping AI-written code (gemma4:e2b): Round 1

1. FIRST REACTION: It sounds like it's trying to solve the noise problem in code reviews, which is something I get constantly. The idea of ranking risk based on call graphs is interesting, if it actually works.
2. WOULD I USE THIS: No, not right now. I'd avoid anything that adds friction to my fast-paced workflow unless it directly speeds up my PR approval process without making me look like I'm blindly trusting an agent.
3. WHAT I DO NOT BELIEVE: The claim that it "does not find bugs in general" is a big red flag, and the evidence is very small—one language, one repo.
4. WHAT IS MISSING: I need to see how it integrates into existing CI/CD pipelines without adding a heavy cognitive load, how it handles complex, dynamic runtime dependencies, and concrete, reproducible performance metrics beyond just the small samples mentioned.
5. WHAT WOULD MAKE ME TRY IT: If you can show me a demonstrable, measurable reduction in the time spent debugging PRs or the number of actual regressions caught in a production cycle.
6. SCORES (number from 1 to 10): 4/10. The core concept sounds plausible for reducing review fatigue, but the evidence is too thin and the promise is too broad.

## Developer shipping AI-written code (gemma4:e2b): Round 2, after the seller's reply

1. FIRST REACTION: Okay, so it’s just a highly filtered suggestion engine for the human reviewer, not an autonomous gatekeeper. That shifts the risk profile significantly.
2. WOULD I USE THIS: Maybe, if the initial backtest shows it cuts down the time spent manually tracing dependencies in large PRs by a measurable amount.
3. WHAT I DO NOT BELIEVE: I still don't fully trust the precision of the "Must check / Worth a glance / Skim" categorization, even if it's just a suggestion, because if it misclassifies something critical, I'm still the one who has to trust the output before I spend my time on it.
4. WHAT IS MISSING: I still need to see how the output is presented—it has to be instantly actionable, not another report to parse—how it handles legacy or poorly documented codebases, and proof that the "reasoning" itself is robust enough to warrant my time investment.
5. WHAT WOULD MAKE ME TRY IT: If the output is so concise that I can glance at it and immediately know where the highest risk lies, saving me minutes of mental mapping.
6. SCORES (number from 1 to 10): 6/10. The focus is much better now; it targets the reviewer's bottleneck, but the initial skepticism about the accuracy of the risk assessment remains high until I see the actual results applied to my codebase.

## QA and release manager (qwen3:1.7b): Round 1

1. FIRST REACTION:  
I’m intrigued by the idea of using a tool that focuses on where code changes can potentially break the system, but I’m concerned about its ability to detect actual bugs and its reliance on a model that doesn’t approve anything. It’s a tool that helps with focus, not necessarily with quality.

2. WOULD I USE THIS:  
No. While it’s useful for identifying where to focus attention, it doesn’t replace the need for thorough testing and code reviews. It’s a helper, not a replacement.

3. WHAT I DO NOT BELIEVE:  
It doesn’t find bugs in general. The claims about its accuracy are too optimistic, especially when it comes to detecting real issues in complex codebases.

4. WHAT IS MISSING:  
A clear way to measure its effectiveness, better integration with existing CI/CD pipelines, and more transparency in how it arrives at its conclusions.

5. WHAT WOULD MAKE ME TRY IT:  
If it could actually find bugs and approve them, and if it provided a reliable way to track what it was doing, I’d try it.

6. SCORES: 4  
I’m moderately satisfied with the claims, but I’m not fully convinced that it can deliver on its promises.

## QA and release manager (qwen3:1.7b): Round 2, after the seller's reply

1. FIRST REACTION:  
I’m still cautious. The tool helps identify where to focus attention, but it doesn’t approve builds or find bugs on its own. It’s useful for guidance, not for quality assurance.

2. WOULD I USE THIS:  
No. It’s a helpful tool for improving review efficiency, but it doesn’t replace the need for full testing and code reviews. It’s a support tool, not a replacement.

3. WHAT I DO NOT BELIEVE:  
It doesn’t find bugs in general. The claims about its accuracy are still unclear, especially when it comes to detecting real issues in complex codebases.

4. WHAT IS MISSING:  
A clear way to measure its effectiveness, better integration with existing CI/CD pipelines, and more transparency in how it arrives at its conclusions.

5. WHAT WOULD MAKE ME TRY IT:  
If it could actually find bugs and approve them, and if it provided a reliable way to track what it was doing, I’d try it.

6. SCORES: 4  
I’m still moderately satisfied with the claims, but I’m not fully convinced that it can deliver on its promises. I would still want to see how it performs in real-world scenarios with actual bugs.
