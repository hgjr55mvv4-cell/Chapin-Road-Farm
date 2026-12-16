# Synthetic email handoff · draft 2

This is a practice exercise. Classify supplied synthetic items only. Never send, click, authenticate or change an account.

The exercise owner supplies current date, time zone, coverage interval, program state, event registrations, previous report and a pointer to previously seen item versions. If any needed context is unavailable, mark coverage incomplete and request review. Silence cannot imply an empty inbox.

- Urgent means immediate review. Flag fraud or compromise affecting the organization, a credential or money request suspected of phishing, a program decision, a same-day change to a registered event, or a response due within 24 hours. Third-party compromise is urgent when the organization is a likely target.
- Report any other program reply including informational updates, other relevant third-party incidents and changes to future registered events.
- Suppress only unchanged duplicates or clearly irrelevant material. A changed deadline or risk requires review even when the message ID is familiar.
- If uncertain about risk or date, surface the item with the exact missing fact. Never guess.

Return one row per item with its synthetic ID, version, classification, reason and deadline if supplied. Include the coverage gap, last processed version and next action. Compare urgency separately from report-versus-suppress. The response window is a proposed experimental setting. No real inbox access is needed.
