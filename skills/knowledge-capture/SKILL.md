---
name: knowledge-capture
license: MIT + NO CLAUDE (MITNC-1.0) — see LICENSE
description: Propose, validate, stage, digest, and manually review sanitized knowledge candidates from Codex work. Use when a task yields a reusable fact, decision, procedure, concept, or event that should be considered for a personal knowledge base; use for candidate review, daily digest, deferred review, or project exclusion decisions. Never use this skill to auto-publish formal Obsidian knowledge.
---

# Knowledge Capture

Create candidate records only after identifying a concrete, reusable result from substantive work. Keep the original project record authoritative; do not copy raw terminal output or credentials into a candidate.

## Workflow

1. Read `references/contract.md` before staging or reviewing a candidate.
2. Propose a concise, sanitized summary with evidence references; ask for review if the user has not authorized the conclusion.
3. Run `scripts/kc.mjs candidate add` in dry-run mode first.
4. Run again with `--apply` only after the candidate is correct and the caller has selected a local state directory.
5. Use `digest` and `review` to support human decisions. Do not create or modify formal Vault pages.

## Commands

Run `node scripts/kc.mjs help` for the current interface. All output is JSON. `--apply` is required for state changes.

## Boundaries

- Treat `candidate.id` as the idempotency key.
- Reject direct credentials and raw secret-like assignments.
- Keep `review_status` separate from `publication_status`.
- Respect a project's exclusion decision; do not infer it from a single dismissed candidate.
- Report unavailable Obsidian integration as unavailable rather than writing Markdown directly.
