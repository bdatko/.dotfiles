---
name: Session Convention Mining
description: Deterministically search OpenCode session history across all projects or narrowed to specific projects/directories, producing evidence-backed findings.
---

# Session Convention Mining

Use this skill to recover prior decisions, conventions, or workflows from OpenCode session history in a repeatable, auditable way. It is **search/investigation** workflow, not a domain convention itself.

## Inputs

- **Scope**: `global` | `project` (`project_id` or worktree path) | `directory` (exact dir or subtree).
- **Topic**: what to recover (keywords, question, decision area).
- **Time boundary** (optional): cutoff/snapshot for replayability (`time_updated <= T`).
- **Output**: evidence matrix, summary, and/or reusable artifact.

## Determinism Contract

- Record a **search manifest** before querying: DB path, snapshot timestamp/cutoff, scope, project/session inventory, observed schema/tables, query-set version, exact commands/SQL, export format.
- Use `sqlite3 -readonly` only. Never mutate the DB.
- Same snapshot + same scope + same query set + same verification rules = same candidate set.
- Pin a cutoff when reproducibility matters; without it, new sessions can change results.
- Prefer `sqlite3 -readonly ... -header -csv` + `mlr` for deterministic tabular inspection.

## Workflow

1. **Scope + snapshot**
   - Resolve scope:
     - `global`: all `session_v2` rows (or legacy `session`).
     - `project`: filter by `project_id` (include worktree/subdirectory sessions sharing project).
     - `directory`: exact `directory = ...` or subtree `directory LIKE ...%`.
   - Capture project/session inventory with stable ordering (`ORDER BY time_updated DESC, id`).
   - Save manifest: scope, IDs/paths, count, cutoff, timestamp.

2. **Schema-aware inventory**
   - Inspect before querying: `.tables`, `.schema session_v2 session_message session_part session message part project`.
   - Confirm searchable content location (`session_message.data`, `session_part.data`, legacy equivalents). Schema is internal and may drift.
   - Note data gaps (e.g., missing part rows, empty legacy tables). Prefer CLI when stable: `opencode session list --format json -n ...`, `opencode session export <id> --sanitize`.

3. **Deterministic candidate search**
   - Define a versioned query set before running it. Use grouped keywords:
     - **domain terms**: topic nouns/files/concepts.
     - **intent terms**: decision/action language (`decision`, `should`, `workflow`, `how to`, `convention`, etc.).
   - Run read-only SQL over scoped message/part `data`; record exact SQL, hit counts, deduped session IDs.
   - Buckets: **high-confidence** (domain + intent) and **broad** (domain only / loose). Keep both.

4. **Export + verify evidence**
   - Export candidates: `opencode session export <ses_...> --sanitize > <tmp>/<ses>.json`.
   - Search exports with fixed patterns (`rg -n -C2 -i ...`) or structured queries; manually verify context.
   - Discard false positives; record exclusion reason.
   - Capture evidence: session id, title, date, directory, matched terms, excerpt/location, confidence.

5. **Synthesize**
   - Separate **observed evidence** from **inferences**.
   - Group findings by question/topic. Cite session IDs/locations for every finding.
   - Include "no evidence found" and known gaps/conflicts.

6. **Package for reuse**
   - If the result should be repeatable, distill into a skill/checklist/template.
   - Keep project-specific findings as worked examples/evidence, not hardcoded logic.

## Guardrails

- **Read-only DB**: `sqlite3 -readonly`; no writes, deletes, migrations, or edits.
- **Schema drift**: detect schema first; fallback to `opencode session list/export`.
- **Privacy**: default to `--sanitize`; redact secrets/tokens/PII before sharing artifacts.
- **Noise/recall**: keyword search misses paraphrases and returns false positives; verify excerpts in context.
- **Scope clarity**: always state scope mode and whether worktrees/subdirs are included.

## Output Template

Use `references/evidence-matrix-template.md`.
