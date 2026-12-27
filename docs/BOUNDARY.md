# Runtime contract

One loopback process. Build static assets first. The browser has no access to the data directory.

| Layer | Reads | Emits |
|---|---|---|
| Registered input | One local pinned JSON, checked by digest and shape | A typed fixed-column frame; reserved slots carry only aggregate presence counts |
| Projection and policy | Date parsing, stage mapping, role codes, daily rule dispatch, absence of a baseline | Row-level evidence, priority and merged inspection outcomes |
| Reporting | Sanitized follow-up IDs and the same inspection result | In-memory review items and daily candidates; no approval, sending or persistence |
| Office | Date, frozen stage filter, communications and source/seat identity | Overview, per-seat contacts, shared mark and queue |

The API deliberately omits names, original titles, notes, document references and precise estimates. Synthetic role tokens are local to this version. Bounds on the two checkbox columns prevent text leakage. Evidence reports whether a field is present. Effort-day flags preserve the non-null predicate, including the zero case. They cannot be used to price work. The interface shows availability instead of sensitive amounts.

One record may have several risk hits, fewer inspection items and several contacts. The key for a conversation is the revision-scoped row ID plus the contact identity. Office views exclude pending confirmation after inspection. A checkmark affects only this browser's current DOM session. It has no effect on the rule engine. The only dependency on a previous snapshot is the explicit 'no baseline' result. The retained local review builder has no persist or send step.

This repository is for inspecting a curated demo. Never direct it at real company files, even while running locally.
