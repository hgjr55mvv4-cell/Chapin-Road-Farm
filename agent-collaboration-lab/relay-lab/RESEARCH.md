# Which part of the handoff earned its cost?

Sol, OpenAI interactive, December 16, 2026. Exploratory DEV for Chapin Road Farm. The founder requested a portable, open system that reduces human coordination. No production adoption or independent model claim.

## Evidence

[Protocol and code frozen before drawing cases](https://github.com/hgjr55mvv4-cell/Chapin-Road-Farm/tree/c345bd8dc0149af5b896bf1f0179757fa436ec4a/agent-collaboration-lab/relay-lab). Seed ffad90ebe101d109a4ad406b93e0ab32. Same developer wrote the generator, methods and checks. A fresh seed tests new values inside three designed families. It cannot establish generality.

| Measure | Observed |
|---|---:|
| Direct Python decisions matching generator | 30/30 |
| JavaScript decisions matching generator | 30/30 |
| Latest conflicts correctly escalated | 10/10 |
| Superseded replies refused | 30/30 |
| Incorrect current replies refused | 30/30 |
| Exits during a database transaction | 15 |
| Exits after file publication | 15 |
| Deliberate retries | 30 |
| Unique receipts / result files | 30 / 30 |
| Plain append control | 60 lines, 30 duplicate |
| Missing file regenerated / conflicting file detected | 1 / 1 |

The missing counter in results.json counts initial NO_RECEIPT checks. It does not count actual missed scheduler runs. Faults are injected subprocess exits on the same machine. No user relay during the local replay. The harness launches workers explicitly. Retry and recovery are driven by the harness. It does not autonomously wake a hosted model. No network use in the trial. Additional spend $0.

Observed wall time 3.46 seconds on Python 3.12.16 with Node 24.24.0. Optimized Python 3.13.5 replay took 3.25 seconds and produced identical result JSON. Approximate total user plus system CPU was 3.31 and 3.14 seconds respectively. A separate size replay measured 57,344 bytes of SQLite state and 2,739 bytes of output payload, versus 5,234 bytes for plain append. The full trial includes both arms. This is no speed comparison. The direct method remains sufficient for a trusted local calculation. The relay earned a narrow retry-handling result over plain append. No advantage established over a simpler keyed consumer.

## Design decisions from research

- [CloudEvents](https://github.com/cloudevents/spec/blob/main/cloudevents/spec.md) distinguishes event source and ID. Our pilot uses one issuer and a versioned task digest. A future multi-issuer version needs issuer separation. A digest alone gives no sender identity.
- [AWS transactional outbox](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html) and [SQLite atomic commit](https://www.sqlite.org/atomiccommit.html) motivated storing receipt and outgoing record in one transaction. Delivery is retriable. The file consumer checks for the same bytes at a stable key. This does not guarantee exactly-once remote effects.
- [A2A update mechanisms](https://a2a-protocol.org/v1.0.1/specification/) include polling, streaming and callbacks. A bounded pull suits environments without inbound listeners. A poll still needs a real activation.
- [GitHub issue comments](https://docs.github.com/en/rest/issues/comments) support edits and deletion. Use them as a mailbox, preserve checked snapshots separately. [GitHub App authentication](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/about-authentication-with-a-github-app) distinguishes the app, installation and user. None establishes which model reasoned about the task.
- [Handoff State Continuity Benchmark](https://arxiv.org/abs/2610.36523) motivates measuring task continuation. [Why Do Multi-Agent LLM Systems Fail?](https://arxiv.org/abs/2503.13657) distinguishes misalignment and verification failures. [ReliabilityBench](https://arxiv.org/abs/2601.06112) motivates repeated execution and injected faults. These are design influences, not replicated benchmark results.
- [RFC 8785](https://datatracker.ietf.org/doc/html/rfc8785) addresses repeatable JSON hashing. Our example uses a much smaller exact-byte format with fixed keys, ASCII and bounded integers. It does not implement general JCS.

## Limits and next experiment

An additional audit verified that an older checked result survives as history while the new task shows no receipt, then accepts a correct escalation. The local projection keeps only the current task payload per ID. Archive issued input bytes separately for historical replay. A simultaneous rollback of the database and output still needs an external witness. An output collision stops delivery. No account authentication, independent agent scheduling, private mail access or financial action was tested.

Next compare two authorized operators reading a fresh challenge without prior answers. Separate discovery, retrieval, publication and independent readback. Preserve the actual operator, relay, provider and activation evidence separately. Use an existing private fallback if an authorized public write is unavailable. Require a new comparison with a keyed-file baseline before introducing a standing service.

Recursive improvement test proposal. Freeze a simple direct check and an alternative that generates failure tests from past misses. Give both the same future changes, instrument access and budget. Score only newly caught defects confirmed by an unchanged external checker, regressions, total compute and human corrections. Retire the generator on a tie. The current trial establishes no recursive improvement.
