# Agent Skill Builder

[![Build Checks & Run Tests](https://github.com/alec-h1/agent-skill-builder/actions/workflows/ci.yml/badge.svg)](https://github.com/alec-h1/agent-skill-builder/actions/workflows/ci.yml)

A **browser studio** and **zero-dependency Python CLI** for crafting lean, audit-ready Agent Skills (`SKILL.md` + optional `references/`, `scripts/`, `assets/`) grounded in the [Agent Skills Best Practices](https://agentskills.io/skill-creation/best-practices) — built as the companion to [Agent Skill Auditor](https://github.com/alec-h1/agent-skill-auditor).

## Browser Skill Studio (No Setup Needed)

Open `index.html` locally (or host on GitHub Pages at `https://alec-h1.github.io/agent-skill-builder/`):

- **100% client-side & zero dependencies:** Strict Content-Security-Policy, zero CDNs, works completely offline, and your files never leave your browser.
- **Guided Best-Practices Authoring:**
  - **3-part Routing Contract:** What the skill does, natural `Use when...` trigger phrases, and `Don't use for...` negative boundaries — automatically protected with YAML `>-` block scalars and angle-bracket sanitization.
  - **Anti-Tunnel-Vision Opt-In Patterns:** Keep compact skills lean and single-file (`Progressive Disclosure: N/A`), or toggle Checklists, Verification / Plan-Validate-Execute Gates, Output Templates, and Bundled Resources only when warranted.
  - **Zero Orphaned Files by Construction:** Every file in `references/`, `scripts/`, or `assets/` carries an explicit load condition auto-linked in `SKILL.md`, and script templates are strictly non-interactive (`.py`, `.sh`, `.mjs`).
- **Live Auditor Guardrails:** Real-time line/token budget meters, 7-dimension Best Practices rubric, generic-filler detection, dense prose-wall alerts, and readiness badge (`Ship Ready` / `Needs Refinement` / `High-Impact Defects`) on every keystroke.
- **Export & Import:** 1-click pure-JS `.zip` skill folder export, `SKILL.md` download, portable `skill-spec.json`, reproducible CLI command, `/skill-craft` synthesis prompt, and drag-and-drop import of existing `SKILL.md` files to refactor.

---

## Python CLI (Optional — for Repos, Automation & CI)

Requires Python 3.9+ (standard library only; no `pip install`).

```bash
# List curated Ship Ready archetypes
python3 skill_builder.py --list-archetypes

# Preview and self-audit an archetype without writing to disk (plan-validate-execute)
python3 skill_builder.py --archetype lean --dry-run --strict

# Scaffold a new skill directory into .agents/skills/
python3 skill_builder.py \
  --name sql-migration-check \
  --summary "Reviews SQL migrations for lock hazards and missing rollbacks." \
  --when "Use when reviewing SQL migration diffs before deployment." \
  --dont-use "Don't use for writing application queries." \
  --step "Check blocking DDL::Flag ADD COLUMN NOT NULL without defaults or non-concurrent indexes." \
  --step "Verify rollback::Confirm a reversible DOWN migration and run sqlfluff lint." \
  --gotcha "CREATE INDEX locks writes::Require CREATE INDEX CONCURRENTLY on PostgreSQL." \
  --output-dir .agents/skills --strict

# Build a ready-to-share .zip archive from a portable JSON spec
python3 skill_builder.py --from-spec skill-spec.json --zip my-skill.zip --strict
```

### Run Unit Tests

```bash
python3 -m unittest discover -s tests -v
```

## Included Agent Skills

This repository stores versioned copies of the two companion skills in `.agents/skills/`:
- **`.agents/skills/skill-craft`** — Lean skill authoring and refactoring workflow.
- **`.agents/skills/skill-audit`** — Structured read-only skill audit workflow, rubric, and structural linter.

## License

Copyright © 2026 `alec-h1`. All Rights Reserved. See [LICENSE](./LICENSE) for details.
