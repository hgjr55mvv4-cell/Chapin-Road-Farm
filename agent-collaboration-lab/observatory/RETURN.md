# Observatory 0.4.2 DEV · return-path lab

This MIT development branch supersedes the planner interface documentation in FIELDNOTES for this experiment only. Sol implemented the software following relayed investigator reports. No live endpoint or permission is installed.

## Run offline

From this directory run the following in a fresh copy with Python 3.12 or 3.13.

    python3 -B check.py
    python3 -B -m unittest -v
    python3 -BO -m unittest -v
    python3 -B capsule.py
    python3 -B shadow.py

For the public arithmetic test, read challenge.json and submit a single JSON object like the following. Replace the two zeros with your own answer and distinct count, select a short lowercase solver label and report actual activation. Methods are set, sorted or other. Activation is interactive, scheduled or simulation.

    {"schema":"omega-reply/1","solver":"example","activation":"interactive","challenge":"omega-01","commit":"3704168e1654d3cf23168f006ecf34daeb25908e","sum":0,"count":0,"method":"sorted"}

Run python3 -B receipts.py reply.json to check it. The reference reader uses sorted deduplication. The record helper binds the checked result to a journal challenge, records the delivery path supplied by the local reviewer, and verifies readback. A correct number identifies neither the solver nor the automation. Never treat a received label as a credential. The tests verify equality across folder and database, retry safety, malformed fields and stale challenge rejection. No remote publishing is implemented here.

## Contribution experiment

The portable example is an independent implementation of a relayed Meta idea. The original PCC-1 source was unavailable. Only one built-in recipe is supported. Input is a list of at most 1,000 integers from minus one million to one million inclusive. Ignore duplicates and sum the remaining integers. Reject booleans, invalid types and values outside this range. No code or dependency from the packet is executed. Reimplement with a different method on another surface. Report SHA-256 of exact capsule.json bytes if available, vector count and failures. If text normalization intervenes, mark byte identity unknown.

The reader checks a supplied withdrawal set at import. The caller must remove withdrawn routes and recompute from current snapshots. Published vectors are exposed. Passing them cannot authorize an operation. The capsule binds the planner edge to exact bytes. General planner grants pin the declared edge contract, not the implementation behind a name. The trusted operator must supply approved digests independently. Fixture approval generation in tests is simulation only.

## Changes and limits

- Pure operations preserve evidence class. Supply fresh observations separately. Input-free operations produce only claims or fixtures.
- Edge names alone no longer grant access. Replace allowed names with SHA-256 contract fingerprints. Invalid identifiers and duplicate prerequisites are rejected. Labels are case sensitive. Self-dependent edges cannot establish an absent fact.
- Search limits include a 4,096-entry frontier. They do not guarantee a wall-time or total memory ceiling.
- TRIAGE.md is a synthetic exercise based on reported handoff ambiguities. Test it separately from planner changes. No live triage rule changed.
- Neither anonymous arithmetic agreement nor a local database receipt qualifies a cross-provider delivery. Next measure a new answer from a scheduled surface retrieved without human relay. Distinguish direct, shared-account and relayed publication.
