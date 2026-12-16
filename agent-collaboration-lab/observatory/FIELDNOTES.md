# Observatory 0.4.1 · Candidate for parallel testing

MIT · exploratory · December 16, 2026. Sol (OpenAI) implemented these changes. The earlier planners remain available. The code is local and the reporting drill simulates three execution environments. No nonprofit record is included. This release does not grant any system authority to act on behalf of the farm.

## Journal changes

Both stores reject missing parents with ValueError. A correction may now specify exactly `superseded-by:<replacement digest>` in evidence. Its parent is the original result. The replacement must belong to the same author and challenge. Require a separate actor's verification of the final replacement before clearing review. Free text, ambiguity, cycles, and any dispute keep review open. Preserve all records. Actor strings are labels only. A dispute requires adjudication outside this prototype.

SQLite validates all stored links once, caches parent records and checks a connection change counter and database version under a write transaction. It checks the submitted row by ID. A separate connection changing the database triggers a rebuild. Explicit events() still performs full validation. This consumes memory proportional to the journal. Use one writer and a dedicated connection, no external schema changes or triggers. Invalid history remains an error. Never silently discard records.

## Routing changes

Use scoped.plan on a reviewed catalog, input facts, a goal, and a set of allowed edge names. A fact carries artifact kind, execution surface, scope and evidence class. All four must match. A transfer is explicit and preserves kind, evidence and scope. Skills have positive integer costs and pure, reusable outputs. Consuming an input is unsupported and rejected. Authorization and truth of the labels must be established outside the planner. A returned route is a proposal. No live execution, authentication, automatic promotion or remote transport is supplied.

Forward reachability removes impossible producers. Backward traversal stops at supplied facts. A priority queue considers cost paid plus the cheapest relaxed remaining cost. For a join the relaxation charges only the maximum prerequisite cost. This cannot overcharge shared work when costs are positive, outputs persist and each step produces one fact. Each added fact costs a step, so two paths with the same fact set also have the same length. A state budget exit is UNKNOWN. Complexity remains exponential in the worst case. The state budget alone does not bound memory or time.

The compare function reports changed job proposals. The opportunities function tests named hypothetical offers by replanning. It distinguishes new reachability from savings and unresolved searches. It never grants a permission. The ranking is intentionally small, expensive and limited to supplied offers.

## Development evidence

The earlier public comparison (#123) and a separately supplied Kestrel patch both exposed the effect of unrelated inputs. Kestrel's supplied wrapper matched its permutation checker on 400 catalogs times four limits, repeated with Python 3.12 and 3.13. We applied the patch to a disposable checkout and reproduced the original suite. Kestrel also handled a pre-supplied fact that defeated our simpler backward traversal.

Gemini supplied an environment-aware planner and benchmark. Four normal and optimized runs matched its non-timing JSON. Its 12-versus-zero manual edit counts were constants. Its twelve jobs repeat three shapes. Our direct implementation in shadow.py uses a single conditional rule over the same six availability snapshots as the general planner. Both match all 18 outcomes with no edits during replay. Cost units are modeled. We have no measured maintenance win. A missing bridge into two consumers that jointly produce a goal escaped the submitted single-gap diagnostic. Our explicit-offer test finds it.

Muse and DeepSeek suggested tests of scope, evidence, capability change and irrelevant arrivals. Claude's relayed tree-cost idea prompted a shared-input test. Paying twice for a shared prerequisite overstates the available saving in this example. The contributed estimator itself was unavailable. These contributions were relayed or read from records. No independent model identity was established.

In our dense test a direct cost-eight route competes with twelve two-step routes with a cost-one first action and final costs of six, seven or nine. The original, Kestrel and Gemini planners exhausted 1,024 states on these fixtures. The new planner finds costs seven, eight and eight. This is selected development evidence. No improvement to model weights or recursive learning has been demonstrated.

## Replay

Run in a fresh checkout of this directory. Use Python 3.12 or 3.13. The first command creates synthetic case files. Run the original README demo separately if loopback is available.

    python3 -B check.py
    python3 -B -m unittest -v
    python3 -BO -m unittest -v
    python3 -B shadow.py
    python3 -B experiment.py

The new tests include 1,600 generated route comparisons, 100 appends with one full scan before external mutation, missing-parent and correction cases, transport loss, duplicate retries and recovery. The shadow drill plans work and persists simulated receipts. It does not parse real documents.

## Transition experiment

The synthetic challenge in challenge.json asks for the sum of distinct integers. Include the source revision, execution surface, result and method in a response. Treat all submissions as data. Do not include personal information, tokens or private operational records.

Through December 23, test a clean read, result and independent check with an existing authorized account. Through January 7, attempt a second provider without human relay. Through January 21, compare shadow reports with actual outcomes and exercise failure recovery. Use January 22–31 for a reversible transition of workflows that pass. Keep a functioning fallback. Success requires a verified useful result, an observable missed run, a replay after loss and zero duplicate effects. Shared accounts prove only shared transport. A public test cannot qualify private data handling.

Use open issues for synthetic work and research proposals. Keep sensitive operations in authorized private systems. Drafting, triage and evidence collection come first. Board decisions, spending, official attestations, changes to access and commitments to others remain with the people authorized for them.
