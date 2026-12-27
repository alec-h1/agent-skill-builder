---
name: skill-craft
description: >-
  Drafts, scaffolds, extracts, or refactors Agent Skills (SKILL.md and bundled
  resources) grounded in real workflows, execution traces, and project
  artifacts. Use when creating a new skill, turning a completed task or runbook
  into a reusable skill, scaffolding a skill bundle, or rewriting a skill after
  an audit. Don't use for read-only scoring, comparing, or auditing existing
  skills (use skill-audit), or for general project docs and always-on rules.
---

# Skill Craft

Build focused, context-efficient Agent Skills grounded in real expertise rather than generic model knowledge.

## Workflow

1. **Ground in real expertise first**
   - Extract from a hands-on task (working steps, corrections made, I/O formats, project facts) or synthesize from real artifacts (runbooks, API specs, schemas, code reviews, git fixes, incident/failure cases).
   - If the request has no concrete domain context yet, ask for the specific conventions, edge cases, or sample workflow before drafting — never pad with generic best practices the model already knows.

2. **Scope a coherent unit & write a sharp trigger**
   - Encapsulate one reusable class of tasks (not a single one-off answer, not an entire discipline).
   - Write `description` as a routing contract: state **what** it does, **when** to use it (using phrases users actually type), and **when not** to use it (`Don't use for...`) whenever near-miss skills exist.

3. **Draft with context economy & calibrated control**
   - **Cut what the agent knows:** Test every paragraph with *"Would the agent get this wrong without this instruction?"* If no, delete it.
   - **Match specificity to fragility:** Explain *why* and allow judgment where multiple approaches work; prescribe exact commands/sequences where steps are fragile, irreversible, or consistency-critical.
   - **Defaults, not menus:** Pick one recommended tool/approach and mention alternatives briefly as escape hatches.
   - **Procedures over declarations:** Teach a reusable method for a class of problems, not a hardcoded answer for one instance.
   - **Opt-in instruction patterns (use only what fits the task):**
     - **Gotchas section** — highest-signal content; concrete, counter-intuitive traps kept inline in `SKILL.md`.
     - **Output template** — short structure inline (or in `assets/` if long/conditional) when format reliability matters.
     - **Checklist** — multi-step workflows with ordering dependencies or verification gates.
     - **Validation loop / Plan-validate-execute** — check work against a validator script/reference before proceeding; for batch or destructive ops, validate a structured plan against a source of truth before mutating.
     - **Progressive disclosure (`references/`)** — only when `SKILL.md` grows past ~300–500 lines or holds conditional bulk; always state the exact condition for loading each file (*"Read `references/<topic>.md` when..."*, never *"see `references/`"*).
     - **Bundled scripts (`scripts/`)** — only when agents repeatedly reinvent deterministic or fragile logic; keep scripts non-interactive, minimal-dependency, with `--help`, clear errors, and structured output.

4. **Scaffold & self-audit deterministically (optional helper)**
   - When scaffolding a skill directory, generating non-interactive script skeletons, exporting a `.zip` bundle, or verifying a draft against the 7-dimension rubric before saving, run [scripts/build_skill.py](scripts/build_skill.py):
     ```bash
     python3 scripts/build_skill.py --archetype lean --dry-run --strict
     python3 scripts/build_skill.py --from-spec spec.json --output-dir <dir> --strict
     ```
   - Skip the script for quick single-file edits where writing `SKILL.md` directly is faster.

5. **Refine from real execution & install**
   - Test the draft on real tasks and read the **agent execution traces**, not just final outputs.
   - Cut instructions that caused detours or false steps; fold every manual correction into `## Gotchas`.
   - For a structured read-only review before finalizing, switch to `skill-audit`, then save with `save_skill` / `update_skill` when the user wants it active across conversations.

## Gotchas

- **Avoid over-engineering (anti-tunnel-vision):** A 30-line skill rarely needs `references/`, `scripts/`, or a checklist. Only add structure that prevents a real failure mode.
- **No orphaned files:** Every file in `references/`, `scripts/`, or `assets/` must be explicitly referenced in `SKILL.md` with a clear trigger for when to use it.
- **Keep `SKILL.md` under 500 lines / ~5,000 tokens:** Put critical rules and gotchas near the top so they survive context pressure.
- **YAML frontmatter traps:** Keep `name` lowercase hyphenated matching the skill directory; quote `description` (or use `>-`) if it contains `: ` (colon-space); omit angle brackets (`<...>`).
- **Avoid dense prose walls:** Don't bury 4+ hard constraints inside one paragraph — lift invariants into short bullets or `## Gotchas` so they aren't skipped under long contexts.
