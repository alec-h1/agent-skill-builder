---
name: skill-audit
description: >-
  Audits, scores, and compares existing Agent Skills (SKILL.md and bundled
  resources) against Agent Skills best practices for context economy,
  trigger quality, progressive disclosure, calibrated control, and structural
  defects. Use when reviewing, grading, or diagnosing one or more existing
  skills without rewriting them yet. Don't use when drafting a new skill from
  scratch or applying edits (use skill-craft).
---

# Skill Audit

Perform a read-only, evidence-based audit of one or more existing Agent Skills. Do not modify target skills during an audit — report findings first, and hand off approved rewrites to `skill-craft`.

## Workflow

1. **Gather skill contents & file inventory**
   - Read `SKILL.md` (via `lookup_skills` or local path) and list all bundled files (`references/`, `scripts/`, `assets/`, `examples/`, `resources/`).
2. **Run deterministic structural checks**
   - If the skill exists on disk, run:
     ```bash
     python3 scripts/check_skill.py <path-to-skill-dir>
     ```
     (Use `--json` for machine-readable output.)
   - If auditing a skill loaded only via `lookup_skills` (no local directory), manually verify: line/token budget (<500 lines / ~5,000 tokens), valid YAML frontmatter, and that every entry in `file_names` is explicitly referenced with a load condition in `SKILL.md`.
3. **Load the scoring rubric**
   - Read [references/audit-rubric.md](references/audit-rubric.md) before grading so ratings (`Strong` / `Moderate` / `Weak` / `N/A`) and severity criteria stay consistent.
4. **Produce the audit report**
   - Present findings using the template below. Ground every gap in concrete evidence (exact section, omitted file, or specific paragraph).

## Output Template

```markdown
### Scorecard
| Dimension | <skill-1> | <skill-2> |
| :--- | :---: | :---: |
| Trigger & description | Strong/Moderate/Weak | ... |
| Real expertise & signal | ... | ... |
| Context economy | ... | ... |
| Progressive disclosure | Strong/Moderate/Weak/N/A | ... |
| Calibrated control & defaults | ... | ... |
| Failure-mode defenses | ... | ... |
| Structural fitness | ... | ... |

### <skill-name> (~N lines, M bundled files)
- **What works:** Concrete strength with evidence.
- **Gaps:** Specific defect (quote section/file/constraint) and why it hurts execution.
- **Highest-leverage fixes:** 2–3 prioritized changes (ordered by impact).
```

## Gotchas

- **Don't penalize lean skills for omitting optional patterns:** Mark `Progressive disclosure` or `Bundled scripts` as `N/A` (not `Weak`) when a compact skill doesn't need them. Score fitness to task fragility, never checklist completeness.
- **Always check for orphaned bundled files:** Files in `references/` or `scripts/` that are never named in `SKILL.md` are invisible to progressive disclosure — treat this as a high-severity defect.
- **Audit trigger and body separately:** A strong body with a vague `description` (or missing `Don't use for...` boundaries near sibling skills) still fails on activation.
- **Never give vague feedback:** Replace generic comments (*"could be clearer"*) with exact citations (*"Step 5 bundles 4 unrelated constraints in one paragraph"* or *"Lines 5–13 explain what a PDF is"*).
