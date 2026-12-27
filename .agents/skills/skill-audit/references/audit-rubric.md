# Agent Skill Audit Rubric

Load this rubric during Step 3 of `skill-audit` to score each skill consistently. Rate every dimension `Strong`, `Moderate`, `Weak`, or `N/A` (only where noted).

## Scoring Dimensions

### 1. Trigger & Description Quality
- **Strong:** States what the skill does, includes natural user phrasings/keywords that should trigger it, and sets clear `Don't use for...` boundaries when sibling skills exist. Valid YAML (no unquoted `: `, no `<angle brackets>`).
- **Moderate:** Clear purpose, but misses natural user phrasing or omits disambiguation from overlapping skills.
- **Weak:** Vague, generic, overly broad, or broken YAML that risks silent activation failure.

### 2. Real Expertise & Execution Signal
- **Strong:** Encodes concrete, non-obvious domain/tool conventions, edge cases, or failure corrections that an LLM would miss without the skill.
- **Moderate:** Mixes genuinely useful procedures with generic boilerplate.
- **Weak:** Reads like LLM-generated textbook advice (*"handle errors appropriately"*, *"follow best practices"*) with little task-specific value.

### 3. Context Economy & Budget
- **Strong:** Under 500 lines / ~5,000 tokens; skips explaining fundamentals the model already knows; high signal per token.
- **Moderate:** Within limits, but carries noticeable filler (marketing preamble, basic concept explanations, or redundant phrasing).
- **Weak:** Over 500 lines / ~5,000 tokens without splitting, or heavily bloated with textbook background.

### 4. Progressive Disclosure & File Hygiene (`N/A` if single-file skill under ~300 lines)
- **Strong:** Every file in `references/`, `scripts/`, `assets/`, or `examples/` is explicitly referenced in `SKILL.md` with a clear condition for *when* to load/run it; all relative links resolve.
- **Moderate:** Files are linked, but load triggers are vague (*"see `references/` for details"*).
- **Weak:** Contains orphaned bundled files never mentioned in `SKILL.md`, broken links, or hides critical always-needed rules in a reference file.

### 5. Calibrated Control & Defaults
- **Strong:** Prescriptive on fragile/irreversible steps, flexible (explaining *why*) where judgment applies; gives one clear default with brief escape hatches; teaches reusable procedures rather than one-off answers.
- **Moderate:** Mostly good, with minor over-prescription on flexible tasks or an unguided list of equal tool options.
- **Weak:** Rigid micromanagement on creative tasks, dangerously vague on fragile/destructive steps, or hardcoded to one narrow instance.

### 6. Failure-Mode Defenses
- **Strong:** Includes concrete, counter-intuitive **Gotchas** inline, plus validation loops or plan-validate-execute gates where mutations/outputs can silently fail.
- **Moderate:** Mentions pitfalls in passing or validates only part of the workflow.
- **Weak:** No gotchas for non-obvious edge cases, or mutates state/files/APIs with zero verification or safety gates.

### 7. Structural Fitness & Scannability
- **Strong:** Easy to scan under long context; uses templates, checklists, or bundled scripts *when warranted* by format strictness, multi-step dependencies, or repetitive deterministic logic — and omits them when unnecessary.
- **Moderate:** Sound content, but packs multiple unrelated hard constraints into dense prose paragraphs, or describes structured output only in prose.
- **Weak:** Hard-to-parse walls of text where constraints get lost, or over-engineered scaffolding for a trivial workflow.

## Anti-Tunnel-Vision Calibration Rules

1. **Lean is a feature:** Never downgrade a concise (<100 line) skill for lacking `references/`, `scripts/`, checklists, or templates unless a concrete failure mode in that workflow proves they are needed.
2. **Evidence over vibes:** Every `Moderate` or `Weak` rating must cite at least one concrete example from `SKILL.md` or bundled files.
3. **Prioritize impact:** In *Highest-leverage fixes*, rank changes that prevent real agent failures (orphaned references, broken triggers, missing validation on mutations, buried gotchas) above cosmetic style tweaks.
