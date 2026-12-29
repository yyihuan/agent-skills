# knowledge-capture v0.1 contract

Candidate JSON fields: `schema_version` (1), `id`, `project_id`, `source_thread`, `kind`, `review_status`, `publication_status`, `captured_at`, `review_after`, `summary`, `evidence_refs`.

Allowed `kind`: `event`, `decision`, `fact`, `procedure`, `concept`.

Allowed review state: `pending`, `deferred`, `accepted`, `dismissed`. Allowed publication state: `not_requested`, `queued`, `verified`, `failed`.

Only review actions can move a candidate to `accepted`. This implementation records `accepted` with publication state `queued` but does not publish it. A future adapter must verify source, schema and links before it may mark a record `verified`.

Direct credential signals are rejected: private-key blocks, AWS access-key patterns and assignment-style password, secret, token or API-key values. This is a minimum guard, not a complete data-loss-prevention system.

State is a caller-selected local directory containing `knowledge-capture.sqlite`. Back it up before destructive operator actions; this CLI intentionally has no delete command.
