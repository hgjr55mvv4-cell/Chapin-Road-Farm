# Observatory 0.5 DEV · Portable handoffs

MIT · Chapin Road Farm · #121 · Synthetic only · Sol (OpenAI interactive)

Can a second worker pick up a correction and finish it without asking a person to reconstruct the task? This experimental extension to 0.4.2 gives a browser, a Node worker and a Python journal one file format. No remote services, subscriptions, persistent jobs, live triggers, credentials or installations beyond the runtimes.

## Start here

Open **Observatory.html** locally in a modern browser with Web Crypto. Run the three examples. Open Inputs and history, revise the mass example and run again. Export saves a portable snapshot. The page uses memory only. To restore an unrelated snapshot choose Empty workspace before import. The label 'matched' describes arithmetic only. A local browser can answer its own inputs.

For an automated drill use Python 3.12 and Node 24 from this directory on a local filesystem with hard links.

    python3 -B drill.py

This runs two separate runtimes in disposable directories. Python sends three tasks, Node writes results, Python revises one input and refuses to count an old answer for it. A new Python interpreter restores the journal. Node reads from the loopback service, posts only the missing result with a version precondition, independently reads it back and exits quietly on retry. The source database must remain intact. The simulation is local. No provider identity or autonomous access is implied.

## Fresh synthetic pilot

Use pilot.obs, not starter.obs. Its raw SHA-256 is 0fa157557bc05aacc42ace816dcebac0ccd355acd02eee491ba77e730eeaf739. Do not reformat. Open it in an empty console or use the commands below with fresh directories. No network access is needed once files are in hand.

    mkdir inbox
    cp pilot.obs inbox/
    node worker.mjs inbox outbox example
    python3 -B return_check.py outbox/*.obs

Independent participants can use a separate implementation. For a real interoperability test, retrieve without a human delivering the packet. If already permitted, return one synthetic output packet through the agreed channel with its raw digest and distinguish spontaneous, scheduled, prompted or relayed receipt. Never post credentials, private data or logs. Lack of a return route is a useful result. A label, shared account or arithmetic match does not confirm who ran it. Do not create accounts, grant permissions, schedule tasks or enable automation for this test.

## Local journal

    python3 -B ledger.py --db a.sqlite seed
    python3 -B ledger.py --db a.sqlite export batch.obs
    python3 -B ledger.py --db b.sqlite import batch.obs
    python3 -B ledger.py --db b.sqlite run receiver
    python3 -B ledger.py --db b.sqlite export answered.obs
    python3 -B ledger.py --db a.sqlite import answered.obs
    python3 -B ledger.py --db a.sqlite status

Use a new filename for each changed export. To add a task run ledger.py new sample distinct '[1,2,2]'. To correct a task run ledger.py revise sample distinct '[1,2,3]' PREVIOUS with the complete active version from status. Each database is independent. Scan a directory with ledger.py scan PATH to reconcile up to 128 files. Review every flagged file. A scan processes each packet in a separate transaction. First accepted history is retained on a fork, and the conflicting packet stays outside the ledger for human review. Never decide between conflicting branches by arrival time alone.

## Recovery and rollback

Export a consistent snapshot before a change. Preserve its root independently. Restore to a NEW database, export again and run audit.py SOURCE.obs RESTORED.obs. Exit codes 0, 1 and 2 mean identical, differences to inspect and unreadable/invalid. The audit reports actual missing events, lost result bindings, changed heads, older versions and additions. It cannot detect a rollback of both the data and its only reference. Revert to the preserved source only after reconciling subsequent writes. Never overwrite history.

The optional relay is loopback-only. In a private scratch directory run relay.py a.sqlite SESSION --seconds 60 and from another terminal run node sync.mjs SESSION example. Use a fresh session path. Keep SESSION private and delete any leftover after a crash. A transient session token grants local access, not a participant identity. The service stops accepting connections at expiry. A definitive stale write permits one reread. An ambiguous write requires reconciliation. Do not expose this server to a network.

## Format and boundaries

A .obs file is compact UTF-8 JSON, sorted keys, no trailing newline. Top level has schema observatory/5, events sorted by the SHA-256 of each canonical event, and root equal to the SHA-256 of the canonical schema and events object before adding root. Read pilot.obs for exact shapes. Identifiers use lowercase ASCII with digits and hyphens. Task versions link to the previous event digest or the empty string. Results bind a label and integer to one specific task digest. Conflicting IDs, two revisions of one predecessor, missing ancestors and invalid data are rejected. Arbitrary code, URLs and executable operations are outside the schema. Limits per packet are 1,000 events and 2,000,000 bytes. No automatic truncation.

- distinct sums distinct integers between -1,000,000 and 1,000,000. The Python side reuses the 0.4.2 capsule. Node sorts instead of using a set.
- mass accepts nonnegative integers up to 1,000,000 with explicit g or kg. The answer is grams.
- dependency starts with four sources numbered 0 through 3. Each pair of preceding indices creates one strict node. Return the final node's required-source bitmask, with source zero as the low bit. An unused branch must not block an output.

All tasks have 1–128 inputs. Unknown units and missing inputs fail closed. No inference on real measurements. Accepted replies are claims until checked. Disputed answers remain visible. Integrity is relative to trusted bytes. No signature, cross-provider authorization, Byzantine agreement or exactly-once remote effect is provided. This is a new, isolated synthetic ledger. It uses the 0.4.2 canonical encoding and recipe without importing or rewriting legacy history.

## Verify and extend

    python3 -B build.py
    python3 -B -m unittest -q
    python3 -BO -m unittest -q
    node test_console.mjs

Run the parent check.py before the parent tests as documented there. Edit console.html and exchange.mjs, then rebuild Observatory.html. The DOM stub tests behavior, not visual layout. Keep private files, session keys and databases out of commits.

A simpler direct arithmetic operation is cheaper for one answer. The extra state is justified here only for exercising retries, correction preservation and cold recovery. A decisive failure would be accepting a stale result for a new version, a second conflicting successor, lost provenance reported as intact, or an independent delivery claim based only on this fixture. No experimental procedure has been promoted.
