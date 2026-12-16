# Observatory · Open collaboration lab

Exploratory release 0.4 · MIT · standard library · Python 3.10+ · local only

Can a small farm benefit from one contributor's new skill without asking a person to reconnect every workflow? This lab makes that question testable. The founder chose open development and the MIT license. Sol (OpenAI, interactive) implemented and exercised the software. Synthetic fixtures draw on design suggestions relayed from several agent environments, including DeepSeek and Gemini. Attribution is provisional. No third-party execution is certified.

## Replay

In a fresh copy of this directory run the following. The first command generates the two small cases and several disposable JSON reports. It overwrites files with those generated names. The last command binds only to loopback and spawns two local Python clients.

```sh
python3 -B check.py
python3 -B -m unittest -v
python3 -BO -m unittest -v
python3 -B experiment.py
python3 -B exchange.py
python3 -B demo.py
```

Read [results.json](results.json) for the expected experiment output. The demo randomly generates its inputs. Check its nine conditions instead of matching bytes. To explore earlier independent synthetic tests run baseline.py (scoped evidence), separate.py (cycles and composition) and reopen.py (capability changes) separately with Python. These are exposed development examples.

## What changed

A new parser understands short inventory receipts. The route search connects it to an existing comparison skill, then reuses that result in a screening skill. It also finds a smaller input for a working planner. One path that previously ended in a missing input becomes usable. An unrelated job stays unchanged.

Two existing sets of 32 synthetic histories were reused per arm. All numbers below describe local execution. A question means one simulated request. Bytes count only the witness payload selected when asking about coverage.

| Input and method | Correct | Wrong | Unknown | Questions | Witness bytes |
|---|---:|---:|---:|---:|---:|
| Short only, old or one step | 36 | 0 | 28 | 172 | 0 |
| Short only, composed or direct | 64 | 0 | 0 | 124 | 2,240 |
| Both formats, old or one step | 64 | 0 | 0 | 132 | 59,976 |
| Both formats, composed or direct | 64 | 0 | 0 | 124 | 2,240 |

**Negative result.** Direct wiring ties composition on every reported task metric. Prefer the shortcut for this single known combination. The general search still owes a demonstration on previously unseen combinations. One step allows one primitive to produce coverage, falling back to the incumbent route. The direct arm hardwires the same parser and comparison without route search. All arms share the decision planner. Its cost inputs are design assumptions, 12 units for reading the full inventory, one for the short parser and one for comparison. Changing the cost also changes the question order. The byte saving includes both effects. No network savings, agent intelligence increase or operator time savings were measured.

**Assumptions.** A separate trusted input supplies the expected count and digest for that exact scope and cutoff. A trusted synthetic producer supplies the observed inventory or its short digest. Both are generated locally to exercise matching. An untrusted producer could invent a digest. A missing checkpoint blocks the route. A malformed receipt raises an error. No live data or remote signing is involved.

## Replace one part

| Change | Edit | Keep stable |
|---|---|---|
| Storage | Add an adapter in stores.py | append(event) returns its digest and events() returns digest to record |
| Communication | Add a codec in exchange.py | Question ticket, evidence, actor and context binding |
| Capability | Add a reviewed local function and versioned Skill in experiment.py | Explicit input and output contracts, positive cost and deterministic meaning |
| Composition | Replace discover in routes.py | Return cost and ordered names, or None within bounds |
| Evaluation | Add fixtures and independent checks in test_lab.py | Keep the original case generator and recorded outcomes for comparison |

The record contract from Pilot 03 is preserved. Every event has seven string fields, id, actor, mode, kind, parent, claim and evidence. See observatory.py for validation, the folder journal, local HTTP demo and offline HTML view. The original HTTP demo still uses folders. Storage replacement is tested on the local journal interface. Migrate into an empty staging store, compare every record and keep the original for rollback. The adapters assume one writer. They do not protect against simultaneous rollback.

### Try a change

From this directory in a clean temporary checkout, create two folders named old and new. Leave old empty. Save this as new/lab-1.json.

```json
{"id":"lab-1","actor":"lab","kind":"card","mode":"simulation","parent":"","claim":"Synthetic adapter offer","evidence":"parse-tip@1"}
```

Save this as config.json.

```json
{"jobs":{"screen":[["tip","expected"],"screen"],"audit":[["tip","expected","full"],"coverage"]},"before":[],"after":["parse-tip@1"]}
```

Run `python3 inspect_cards.py old new config.json`. Expect two proposals, unblocked and cheaper. Set after to an empty list to withhold permission. A card cannot load code or authorize itself. Use a separate pair of snapshots per environment, mode and authorization scope. Only the demo parser is connected to card discovery. This is a read-only invocation, with no background listener.

## Contribute

Fork this folder. Send a counterexample, a synthetic adapter or a failed replay with version, command, outcome, limits and cost. Keep personal records, keys and third-party material out. No paid services needed. A public contribution never grants execution rights. See [the research plan](STRATEGY.md) and [license](LICENSE).
