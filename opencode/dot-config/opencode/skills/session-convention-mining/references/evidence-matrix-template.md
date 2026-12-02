# Session History Search - Evidence Matrix

## Search Manifest

- **DB**: `~/.local/share/opencode/opencode.db` (read-only)
- **Snapshot/cutoff**: `<ISO timestamp or time_updated <= ...>`
- **Scope mode**: `global | project | directory`
- **Scope value**: `<project_id/worktree/directory>`
- **Session inventory**: `<count + query>`
- **Schema observed**: `<tables/columns/data fields used>`
- **Query set version**: `<vN + date>`
- **Queries/commands**: `<exact SQL/CLI commands>`
- **Exports**: `opencode session export <id> --sanitize`

## Candidates

| Session ID | Title | Directory | Updated | Match terms | Bucket | Confidence | Notes |
|---|---|---|---:|---|---|---|---|
| ses_... | ... | ... | ... | ... | high/broad | high/med/low | ... |

## Evidence

| Session ID | Evidence type | Location | Observation | Inference | Confidence |
|---|---|---|---|---|---|
| ses_... | message/part/export | `seq` / `rg` line | What was observed | What it suggests | ... |

## Findings

### <Topic / Question>
- Finding — evidence: `ses_...`

### Gaps / conflicts
- Gap/conflict — evidence: `ses_...` or `no evidence found`
