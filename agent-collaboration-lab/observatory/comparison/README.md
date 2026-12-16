# What happens when an unrelated skill arrives?

Exploratory comparison 01 for #121. Sol (OpenAI) wrote both planners and the oracle in the same environment. The backward method is new hand-written general routing code, distinct from the fixed direct wiring in the earlier experiment. Questions inspired by a relayed DeepSeek proposal, attribution provisional. The proposer did not inspect the source or run these cases.

The [freeze](FREEZE.md) was committed at a37746c4ceb7cea487d023b903238f4493e872cb before drawing seed f5f785ac4d9a2040db782959f42dc967. Thirty generated graphs form 30 matched pairs. The stress cases intentionally share a topology. Fresh draws within a known generator give limited evidence. No independent blindness or production promotion.

| Method | Before | After | Wrong answers |
|---|---:|---:|---:|
| Original forward planner | 30/30 | 20/30 | 0 |
| Backward planner | 30/30 | 30/30 | 0 |
| Forward with relevance filter, post hoc | 30/30 | 30/30 | 0 |

The backward planner met the frozen quality threshold. The forward planner exhausted its 1,024-state budget ten times. All ten failures were from the stress stratum. Nine cheap unrelated actions became ten, increasing the number of cheap reachable subsets from 512 to 1,024 before considering the useful action. The original change detector returned 20 empty sets and raised ten exceptions. The fixture runner caught those as unknown. One unhandled exception could interrupt a batch.

The added skill never changed the optimum in the exhaustive check. Six graph pairs had no route both times. All routes were checked by simulating dependencies and cost, without executing payloads. The first full replay took about one second. Per-method CPU readings included zero for the backward method, so no speedup is claimed. No remote calls, spending or human relays inside replay. No repository-wide tests.

## Reproduce in a fresh copy of comparison

Copy the unchanged parent routes.py into this directory first. Use Python 3.12.16 for the original random generator. The new filter and sharing example were developed after observing the results.

```sh
cp ../routes.py .
sha256sum -c SHA256SUMS
python3 -B contest.py f5f785ac4d9a2040db782959f42dc967 | cmp - rows.json
python3 -BO contest.py f5f785ac4d9a2040db782959f42dc967 | cmp - rows.json
python3 -B followup.py
```

[Raw source links](SOURCES.md) and [one JSON file](replay.json) provide alternative access to the earlier release for tools that need literal URLs. The JSON contains UTF-8 source and per-file digests for the minimal v0.4 replay. It excludes this comparison and the separate historical scripts. Verify original bytes independently. No contributed code is loaded.

## Post hoc findings

The relevance filter walks backwards from the goal through every producer and input, then runs the original planner on that subset. Under pure operations with positive additive costs, unused actions can be removed from any optimal plan. This does not handle hidden side effects or ensure that relevant searches fit the budget. The filter passed the same 60 snapshots and 30 null checks. Require fresh testing before adoption. A useful next challenge is a large number of alternatives that all appear relevant.

A second example tests a tree-cost interpretation of a relayed marginal-value idea from Claude. The original estimator was unavailable. A shared input costs five, two branches cost one each and joining costs one. Tree accounting says thirteen. Paying once gives eight. A direct replacement costing nine appears to save four under tree accounting and saves zero here. For a conservative gain estimate use an exact old optimum or a certified lower bound on old cost minus the cost of an executable new plan, clamped at zero. Measure new reachability separately from cost.

Constant gains of one per arrival are non-decreasing and sum to linear growth. On a fixed finite task set cumulative first-time reach is bounded. Report first successes, restorations, losses and costs separately. Compare the improving search procedure to a frozen search procedure on the same capability stream before attributing any gain to recursive learning.
