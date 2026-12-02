---
name: Dev Docs Workflow
description: Document as you develop — write or update plans, checklists, decision records (ADRs), changelogs, proposals, and handoff notes; adopt a docs structure in an existing project; run docs reorgs and decision backfills.
---

# Dev Docs Workflow

Use this skill when creating or updating project documentation during development: plans, checklists, design notes, decisions, changelogs, and handoff docs. The goal is lightweight, durable documentation that keeps intent, decisions, and status traceable while work is in progress.

## Principles

- **Document as you develop**: update docs in the same change as the code/behavior/process they describe.
- **Separate intent from status from rationale**: keep "why", "what we decided", and "what shipped" distinct but linked.
- **Prefer small, linked records**: short docs with stable links beat large stale narratives.
- **Automate facts, hand-write judgment**: generate or lint derivable facts where possible; write rationale, tradeoffs, and constraints by hand.
- **Be explicit about uncertainty**: mark deferred, unknown, proposed, accepted, or superseded states clearly.
- **No stubs, no budget creep**: create a doc when its first real content exists; an empty directory is fine, an empty page is not. If the whole rationale is one sentence in a commit message, it does not need a doc.

## Documentation Structure

Adapt names to the project, but keep these responsibilities clear.

**Default to the small layout** — intent, plan, decisions, changes — and add tiers only when a real reader needs them (see `## Scale Threshold`).

### Axes (create lazily, never as stubs)

| Home | Reader need | Source of truth for |
|---|---|---|
| `docs/tutorials/` | learning a skill step by step | guided first-run paths |
| `docs/how-to/` | accomplishing one task | task recipes |
| `docs/reference/` | looking up exact facts | schemas, flags, signatures, catalogs |
| `docs/explanations/` | understanding why it is this way | design rationale, tradeoffs, history |

### Fixed tiers (outside the axes)

| Home | Contains | Rule |
|---|---|---|
| `docs/intent/` (or `objectives/`) | why the work exists, what it teaches or enables, scope, non-goals | **Intent only** — no module names, keys, or wiring; implementation docs link *down* to it |
| `docs/ideation/` | raw brainstorm and research transcripts | Append-only; never curated in place; closes with a **"Led to"** section linking what it produced |
| `docs/development/decisions/` | one record per meaningful choice | See ADR format; an index lists them |
| `docs/development/changes/` | dated change records, per domain | Newest first; each entry links its decision |
| `docs/development/checklists/` | build-status trackers | `Done` + `Coverage` are separate columns |
| `docs/development/proposals/` | designs not yet accepted | Staging only; dissolve into TODO + decision records when resolved |
| `docs/development/process/` | how this project documents and verifies | The single prose source; entry points link to it |

### Root entry points

| File | Audience | Contains |
|---|---|---|
| `README` | everyone | what the project is, how to run it, doc map |
| `AGENTS.md` | agents | stable always-on rules, commands, links into `docs/` |
| `CONTRIBUTING` | humans | the same rules as `AGENTS.md`, in human voice |
| `TODO` | everyone | what is planned, not yet built |
| `CHANGELOG` / `CHANGES` | everyone | release-level pointers only |
| `docs/README.md` | everyone | the tier map: "where does this go?" |

**One doc, one home.** Content moves when its axis changes, in the same change that changes the content. Links flow toward the source of truth (intent → plan → checklist → reference/decisions), never sideways into a second copy.

## Routing and Ownership

Route by the reader's question before writing:

| Question | Home |
|---|---|
| Where do I start? | `README`, `CONTRIBUTING`, `docs/README.md` |
| What are we building, and what is out of scope? | intent / objectives |
| What is planned but not built? | `TODO` / plan |
| Is it built? | checklist / status |
| Why is it this way? | decision record / explanation |
| What changed, and when? | changelog |
| What did we consider and discard? | ideation / proposal |
| How do we document here? | `docs/development/process/` |

Ownership rules:

- **Name the canonical branch.** One branch owns doc structure. Do not re-org docs on a long-lived feature branch — branches diverge while guards stay green.
- **Partition by domain.** With parallel workstreams, use `intent/<area>.md` and `changes/<area>.md` rather than one shared file; this cuts merge conflicts and keeps each tracker readable.
- **Optional metadata for long-lived docs**: `owner`, `last-verified`, `review-by`. Skip it for short-lived plans.
- **Hand-written docs by default.** Generated tables or blocks are allowed in `docs/reference/` (and elsewhere) only when marked as generated (`do not hand-edit`) or delimited by markers. Caches and runtime scripts live outside the doc tree.

## Agent Rules

- **Read before writing**: inspect existing docs, naming, and status conventions; extend them before inventing new structure.
- **Route before writing**: use the routing table; do not invent a seventh home for a question that already has one.
- **Update the closest source of truth**: don't create a new doc when an existing checklist/decision/change record should be updated.
- **Link across records**: plan → decision → implementation/change → follow-up. Every decision should point to affected docs/code; every shipped change should point back to its decision/plan when relevant.
- **Keep the entry-point boundary clear**: stable, always-on agent rules in `AGENTS.md`; detailed, evolving, or task-specific material in `docs/`. `AGENTS.md` and `CONTRIBUTING` may overlap, but both must point at the same prose policy — never diverge.
- **Record decisions at decision time**: when a meaningful choice is made, capture context/options/tradeoff before it gets lost in chat.
- **Mark status visibly**: `proposed`, `accepted`, `shipped`, `deferred`, `superseded`, `rejected`. Don't leave stale "planned" docs after shipping.
- **Ship docs with work**: if behavior, workflow, or interfaces change, update relevant docs/checklists/changelog in the same change.
- **Leave a verification trail**: any claim that something is "shipped" names the test or command that proved it.

## Adopting in an Existing Project

Adopt incrementally (no big-bang doc rewrite):

1. **Inspect existing docs**: review `AGENTS.md`, `README`, `docs/`, and current conventions.
2. **Pick canonical homes**: map doc responsibilities to existing locations; don't duplicate.
3. **Start with active work only**:
   - plan/checklist for current scope
   - decision record for the next real decision
   - change entry on ship/handoff
4. **Add entry-point links**: update `AGENTS.md`/`README` to link to detailed docs.
5. **Add a docs index** (`docs/README.md`): one "where does this go" map, even if it only links the homes that already exist.
6. **Name the canonical branch** in the docs index.
7. **Backfill on touch**: add or improve docs only when touching related code/docs.

```text
existing-project/
├── AGENTS.md                  # stable always-on rules + links to docs
├── README.md                  # entry point + doc map
├── TODO.md                    # what's planned
├── CHANGELOG.md               # release-level pointers
├── docs/
│  ├── README.md               # tier map: where does this go?
│  ├── intent/                 # why the work exists (no implementation detail)
│  ├── ideation/               # raw transcripts, append-only, "Led to"
│  ├── development/
│  │  ├── decisions/           # records + index
│  │  ├── changes/             # per-domain, newest first
│  │  ├── checklists/          # Done + Coverage
│  │  └── proposals/           # unaccepted designs (staging)
│  └── explanations/           # design rationale
└── src/...                    # same change updates docs when needed
```

## Scale Threshold

Match the structure to the real reader load:

| Repo size | Homes | Guards |
|---|---|---|
| Small / single stream | intent, plan, decisions, changes | manual quality check |
| Multi-stream or long-lived | + per-domain partitioning, ideation, proposals, checklist `Coverage`, decision index | link guard, coverage guard, generated-drift guard |

Split a tier only when a real reader needs it. If an axis stays empty for a long stretch, fold it away rather than maintaining a letter of the alphabet.

## Development Workflow

1. **Start / scope**
   - Identify the source-of-truth doc. Create or update a plan/checklist with goal, scope, non-goals, and acceptance criteria.
2. **Plan**
   - Break work into verifiable steps/phases. Record assumptions and open questions.
3. **Decide**
   - For meaningful tradeoffs, write a decision record: context, options considered, decision, consequences, reopen conditions.
4. **Implement**
   - As work lands, update checklist/status and links. Keep notes factual; move durable rationale into decisions/design docs.
5. **Ship / handoff**
   - Ship only after verification. Mark `shipped` **with** the tick, never from intent. Record the verification command, migrations/rollback, risks, and the next action for deferred items. If the project versions on handoff, make the bump the final step. If the project delegates git to the user, never commit or push without an explicit ask.

## Migration and Reorg

- Move files with history (`git mv`). During a re-org, move content **byte-identical**, then edit in separate changes — a reorg review should be a tree diff, not a rewrite.
- **Backfill decisions**: reconcile each record against its source doc. A backfilled record may not claim more finality than its source; reduce the source to a pointer once the record exists.
- Keep provisional decisions provisional, with reason and reopen trigger, until resolved.
- Run the guards before and after. A green guard proves *intact*, not *correct*.

## Automation and Verification

- **Automatability test**: before hand-writing a table, list, or signature block, ask "is this derivable from code, schema, or a catalog?" If yes, it is a generation candidate — mark it (`Derived from <source> — generated; do not hand-edit`) or delimit the block with markers.
- **Never automate**: intent prose, decision records, changelog entries, tutorials, explanations. Automate facts and verification; hand-write selection and judgment.
- **Guard layer**, run in the normal suite so drift fails CI, not a reader:
  - relative-link check (links resolve after any move);
  - coverage check (every shipped item is documented in intent or a checklist);
  - generated-drift check (generated blocks match their source).
- Automation catches *broken*; only a human judges *wrong*.

## Record Formats

### Decision Record

```md
# NNNN - Title

- Status: proposed | accepted | provisional | superseded by NNNN | rejected
- Date: YYYY-MM-DD
- Related: plan/checklist/issue/PR/docs

## Context
What problem or constraint required a decision?

## Options considered
- Option A - tradeoffs
- Option B - tradeoffs

## Decision
What was chosen? State it so a newcomer can follow it without the meeting.

## Consequences
What becomes easier/harder? What follow-up is required?

## Reopen if
What facts/constraints would invalidate this decision?
```

Maintain an **index** (`decisions/README.md`): one row per record with number, title, and status. Number sequentially, zero-padded. A superseded record keeps its body and points forward.

### Checklist

```md
| Done | Coverage | ID | Item | Maps to | Notes |
|---|---|---|---|---|---|
| - [ ] | ⬜ | 1.1 | <task> | <existing code/data> | <link> |
```

- **Done** — checkbox for this work: `[ ]` not built, `[x]` built and verified (test + docs in the same change).
- **Coverage** — whether existing work already satisfies the item: ✅ covered, 🟡 partial, ⬜ none. This is *not* the same as Done; keep the distinction.
- **Maps to** — the nearest existing code/doc, or `—`.
- **Notes** — link to the design/decision doc.

End with **Totals** and a **Deferred follow-ups** table (`D.1`, `D.2`, …) carrying reopen triggers. Deferrals are visible debts, not scope.

### Changelog

Two levels:

```md
## YYYY-MM-DD - Short title
- Status: shipped | partial | deferred
- Summary: what changed
- Rationale: why
- Impact: user/dev/operator impact, migration, risk
- Links: decision/plan/PR/issue/docs
```

- **Release-level** (`CHANGES.md`): curated pointers only, newest first, linking the per-domain changelogs and decisions.
- **Per-domain** (`changes/<area>.md`): dated intent changes, newest first, each linking its decision record.

Keep both hand-written. Do not fragment-assemble them from commits.

### Plan

```md
# <Work item>
- Status: proposed | in-progress | shipped | deferred
- Owns: <what this plan is the source of truth for>
- Does not own: <where intent/rationale live instead>
- Goal:
- Non-goals:
- Acceptance:

## Tasks
- [ ] Step - verification - doc link
- [x] Step - verification - doc link
```

### Proposal

```md
# <Design name>
- Status: proposed | rejected | dissolved into <decision/TODO>
- Problem / constraints
- Proposed design
- Alternatives
- Open questions
```

A proposal is staging. Once accepted, move the rationale into decision records and the remaining work into `TODO`; leave a pointer.

### Ideation Transcript

Append-only. Never edit prior turns to look smarter in hindsight. Close with:

```md
## Led to
- <decision record / design doc / plan this produced>
```

## Quality Check

Before finishing, confirm:

- Every changed behavior has a doc home and a link in both directions.
- Every `shipped` claim names its verification.
- Decisions have context, consequences, and reopen conditions; superseded ones point forward.
- Checklists reflect reality (`Done` vs `Coverage`), and deferred items have a next action.
- Entry points point to detail; no duplicated rationale.
- Intent docs contain no implementation vocabulary; implementation docs link down to them.
- No stub pages, no generated artifacts or cache files under doc directories.
- The docs index and canonical branch are current.
