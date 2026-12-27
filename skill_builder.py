#!/usr/bin/env python3
"""Agent Skill Builder CLI — zero-dependency Agent Skill generator + self-auditor.

Scaffolds focused, context-efficient Agent Skills (SKILL.md + optional
references/, scripts/, assets/) from CLI flags, archetypes, or JSON specs,
and immediately self-audits every generated bundle against Agent Skills Best
Practices.

Zero external dependencies (Python 3.9+ stdlib only). Non-interactive.
"""

from __future__ import annotations

import argparse
import ast
import copy
import json
import re
import sys
import textwrap
import zipfile
from pathlib import Path
from typing import Any

BUNDLED_DIRS = ("references", "scripts", "assets", "examples", "resources")
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
REF_PATTERN = re.compile(
    r"(?:(?:\./)?(?:references|scripts|assets|examples|resources)/[A-Za-z0-9._/\-]+)"
)
VAGUE_REF_RE = re.compile(
    r"\b(?:see|check|refer to)\s+`?(?:\./)?(?:references|scripts|assets|examples|resources)/`?\s*(?:for\s+(?:more\s+)?details?|folder|directory)?",
    re.IGNORECASE,
)
FILLER_PATTERNS = (
    (
        re.compile(r"^#{1,3}\s+what\s+is\b", re.IGNORECASE | re.MULTILINE),
        "Textbook intro heading ('What is ...') — omit basics the model already knows",
    ),
    (
        re.compile(r"\bhandle\s+errors\s+appropriately\b", re.IGNORECASE),
        "Generic boilerplate phrase ('handle errors appropriately')",
    ),
    (
        re.compile(r"\bfollow\s+best\s+practices\b", re.IGNORECASE),
        "Generic boilerplate phrase ('follow best practices')",
    ),
    (
        re.compile(r"\bensure\s+(?:proper|good)\s+(?:error\s+handling|security|performance)\b", re.IGNORECASE),
        "Vague directive without concrete criteria",
    ),
)
GOTCHA_HEADING_RE = re.compile(
    r"^#{1,3}\s+.*(?:gotcha|pitfall|caveat|failure\s+point|common\s+mistake|anti-pattern|trap)",
    re.IGNORECASE | re.MULTILINE,
)
VALIDATION_RE = re.compile(
    r"\b(?:validat|verif|re-run|dry[- ]run|check\s+the\s+output|confirm\s+all|repeat\s+until|test\s+case)\w*\b",
    re.IGNORECASE,
)
TRIGGER_WHEN_RE = re.compile(
    r"\b(?:use\s+(?:this\s+skill\s+)?when|use\s+for|trigger\s+when|activate\s+when|invoke\s+when)\b",
    re.IGNORECASE,
)
TRIGGER_DONT_RE = re.compile(
    r"\b(?:don'?t\s+use|do\s+not\s+use|not\s+for|rather\s+than)\b",
    re.IGNORECASE,
)
SHELL_INTERACTIVE_RE = re.compile(r"\bread\s+-[a-zA-Z]*p\b")
JS_INTERACTIVE_RE = re.compile(r"\breadline\.createInterface\b")


ARCHETYPES: dict[str, dict[str, Any]] = {
    "lean": {
        "name": "sql-migration-check",
        "title": "SQL Migration Check",
        "summary": "Reviews SQL schema migration files for lock hazards, missing rollbacks, and soft-delete filter regressions.",
        "trigger_when": "Use when reviewing, auditing, or approving SQL migration files before deployment.",
        "trigger_dont": "Don't use for writing application queries or provisioning new databases.",
        "purpose": "Inspect SQL migration diffs for production safety before merging. Keep feedback grounded in exact statements and table sizes.",
        "control_mode": "calibrated",
        "include_checklist": False,
        "steps": [
            {
                "title": "Inspect the migration diff and target table metadata",
                "detail": "Read the migration file and confirm whether affected tables exceed 1M rows or serve live traffic.",
            },
            {
                "title": "Check for blocking DDL and unsafe defaults",
                "detail": "Flag `ALTER TABLE ... ADD COLUMN ... NOT NULL` without a default, unindexed foreign keys, or non-concurrent index creation on PostgreSQL.",
            },
            {
                "title": "Verify rollback path and validation query",
                "detail": "Confirm a reversible `DOWN` migration (or explicit expand-contract note) exists and run `sqlfluff lint` or the repo's dry-run validator before approval.",
            },
        ],
        "validation_loop": {
            "enabled": False,
            "mode": "validate",
            "command": "",
            "criteria": "",
        },
        "output_template": {
            "enabled": False,
            "language": "markdown",
            "content": "",
        },
        "gotchas": [
            {
                "title": "CREATE INDEX locks writes by default",
                "detail": "On PostgreSQL, require `CREATE INDEX CONCURRENTLY` outside an explicit transaction block (`-- no-transaction`).",
            },
            {
                "title": "Soft-deleted rows skew unique constraints",
                "detail": "When a table has `deleted_at`, scope unique indexes with `WHERE deleted_at IS NULL` so re-created records do not collide.",
            },
        ],
        "bundled_files": [],
    },
    "validated": {
        "name": "config-batch-migrator",
        "title": "Config Batch Migrator",
        "summary": "Migrates legacy service YAML config files to schema v2 using a strict plan-validate-execute loop with automatic backups.",
        "trigger_when": "Use when bulk-migrating service config files across repositories or upgrading config schema v1 to v2.",
        "trigger_dont": "Don't use for editing a single live secret or debugging runtime environment variables.",
        "purpose": "Migrate legacy configuration files safely without partial writes or silent key loss. Never mutate files until the generated plan passes validation.",
        "control_mode": "prescriptive",
        "include_checklist": True,
        "steps": [
            {
                "title": "Discover legacy v1 config files",
                "detail": "List every `service.yaml` with `schema_version: 1` (or missing `schema_version`) and skip files already at `schema_version: 2`.",
            },
            {
                "title": "Generate a dry-run migration plan",
                "detail": "Produce a structured mapping of source path, renamed keys, deprecated fields dropped, and target path before touching disk.",
            },
            {
                "title": "Archive originals and apply v2 output",
                "detail": "Copy each original file to `<file>.v1.bak`, write the v2 config, and verify every migrated file parses cleanly.",
            },
        ],
        "validation_loop": {
            "enabled": True,
            "mode": "plan-validate-execute",
            "command": "python3 -m json.tool migration-plan.json && yamllint -s config/",
            "criteria": "Zero unmapped custom keys, zero YAML syntax errors, and every v1 file has a `.v1.bak` backup before reporting completion.",
        },
        "output_template": {
            "enabled": True,
            "language": "markdown",
            "content": "| File | Action | Dropped Keys | Backup |\n| :--- | :--- | :--- | :--- |\n| `config/api.yaml` | Migrated v1 -> v2 | none | `config/api.yaml.v1.bak` |",
        },
        "gotchas": [
            {
                "title": "Never overwrite an already-migrated file",
                "detail": "Check `schema_version` first; running the v1->v2 rename map twice corrupts nested `timeout_ms` keys.",
            },
            {
                "title": "Preserve custom comment annotations",
                "detail": "If a file contains `# owner:` headers, carry them into the top of the v2 file so CODEOWNERS automation stays intact.",
            },
        ],
        "bundled_files": [],
    },
    "progressive": {
        "name": "webhook-incident-triage",
        "title": "Webhook Incident Triage",
        "summary": "Diagnoses failing outbound webhook deliveries, signature mismatches, and retry storms using targeted diagnostic playbooks.",
        "trigger_when": "Use when investigating failed webhooks, HTTP 4xx/5xx delivery spikes, HMAC signature errors, or retry queue backlogs.",
        "trigger_dont": "Don't use for designing new webhook payload schemas or onboarding new partner endpoints.",
        "purpose": "Isolate the root cause of webhook delivery failures quickly without loading unrelated partner documentation into context.",
        "control_mode": "calibrated",
        "include_checklist": False,
        "steps": [
            {
                "title": "Classify the failure signature",
                "detail": "Inspect the latest 20 failed delivery events and group them by HTTP status code, timeout class, or TLS/DNS error.",
            },
            {
                "title": "Load only the matching diagnostic reference",
                "detail": "Follow the conditional reference triggers below instead of reading every playbook up front.",
            },
            {
                "title": "Verify recovery on a single canary replay",
                "detail": "Replay one failed event ID and confirm HTTP 2xx plus idempotent downstream state before re-enabling bulk retries.",
            },
        ],
        "validation_loop": {
            "enabled": True,
            "mode": "validate",
            "command": "curl -sS -o /dev/null -w '%{http_code}\\n' <canary-replay-endpoint>",
            "criteria": "Canary replay returns HTTP 200-204 within 3s and does not create duplicate downstream records.",
        },
        "output_template": {
            "enabled": False,
            "language": "markdown",
            "content": "",
        },
        "gotchas": [
            {
                "title": "Re-serialized JSON breaks HMAC signatures",
                "detail": "Always verify signatures against the raw request body bytes, never a re-encoded JSON dictionary.",
            },
            {
                "title": "Check clock skew before rotating secrets",
                "detail": "Endpoints reject valid signatures when timestamp headers drift past 300 seconds; verify NTP sync first.",
            },
        ],
        "bundled_files": [
            {
                "path": "references/signature-debugging.md",
                "load_when": "Read `references/signature-debugging.md` when deliveries fail with HTTP 401/403 or HMAC mismatch errors.",
                "content": (
                    "# Webhook Signature Debugging\n\n"
                    "Load only when investigating HTTP 401/403 or HMAC verification failures.\n\n"
                    "## Checks\n"
                    "1. Confirm header name (`X-Webhook-Signature-256`) and prefix (`sha256=`).\n"
                    "2. Compare raw payload byte length and UTF-8 encoding before hashing.\n"
                    "3. Verify whether a dual-secret rotation window is active and test both current and previous keys.\n"
                ),
            },
            {
                "path": "references/retry-backoff.md",
                "load_when": "Read `references/retry-backoff.md` when deliveries fail with HTTP 429/5xx or queue depth is growing.",
                "content": (
                    "# Retry & Backoff Diagnostics\n\n"
                    "Load only when triaging HTTP 429 rate limits, 5xx spikes, or dead-letter queue growth.\n\n"
                    "## Checks\n"
                    "1. Respect `Retry-After` headers before scheduling exponential backoff.\n"
                    "2. Cap concurrent partner deliveries to avoid thundering-herd retries after an outage.\n"
                    "3. Replay dead-letter batches in chunks of 50 with a 5-second pause between chunks.\n"
                ),
            },
        ],
    },
    "scripted": {
        "name": "release-changelog-gate",
        "title": "Release Changelog Gate",
        "summary": "Validates CHANGELOG.md formatting, SemVer bump alignment, and unreleased entries before tagging a release.",
        "trigger_when": "Use when preparing a release, verifying CHANGELOG.md entries, or checking version bumps before creating a git tag.",
        "trigger_dont": "Don't use for writing marketing announcements or triaging bug issues.",
        "purpose": "Run deterministic changelog verification before cutting a release tag so malformed headings or empty sections never ship.",
        "control_mode": "prescriptive",
        "include_checklist": False,
        "steps": [
            {
                "title": "Run the deterministic changelog validator",
                "detail": "Execute `python3 scripts/verify_changelog.py CHANGELOG.md --json` and inspect all reported defects.",
            },
            {
                "title": "Apply release policy rules if version classification is ambiguous",
                "detail": "Check breaking-change and deprecation rules only when deciding between minor and major SemVer bumps.",
            },
            {
                "title": "Re-run validation after fixes",
                "detail": "Confirm the validator exits `0` with zero errors before proposing the git tag command.",
            },
        ],
        "validation_loop": {
            "enabled": True,
            "mode": "validate",
            "command": "python3 scripts/verify_changelog.py CHANGELOG.md --json",
            "criteria": "Exit code is 0, target version heading exists with ISO date `YYYY-MM-DD`, and at least one bullet is listed under the version.",
        },
        "output_template": {
            "enabled": False,
            "language": "markdown",
            "content": "",
        },
        "gotchas": [
            {
                "title": "Avoid date-locale ambiguity",
                "detail": "Always use ISO-8601 `YYYY-MM-DD` dates in release headings; `MM/DD/YYYY` breaks release parsers.",
            },
            {
                "title": "Keep the script non-interactive",
                "detail": "Pass file paths and flags explicitly; never invoke prompts in CI or agent shells.",
            },
        ],
        "bundled_files": [
            {
                "path": "scripts/verify_changelog.py",
                "load_when": "Run `python3 scripts/verify_changelog.py <path> --json` in Step 1 and Step 3 to validate changelog structure deterministically.",
                "content": (
                    "#!/usr/bin/env python3\n"
                    '"""Non-interactive CHANGELOG.md validator (stdlib only)."""\n\n'
                    "import argparse\n"
                    "import json\n"
                    "import re\n"
                    "import sys\n"
                    "from pathlib import Path\n\n"
                    'VERSION_RE = re.compile(r"^##\\s+\\[?v?(\\d+\\.\\d+\\.\\d+)\\]?\\s+-\\s+(\\d{4}-\\d{2}-\\d{2})\\s*$", re.MULTILINE)\n\n\n'
                    "def validate(path: Path) -> dict:\n"
                    "    if not path.is_file():\n"
                    '        return {"ok": False, "errors": [f"File not found: {path}"], "versions": []}\n'
                    '    text = path.read_text(encoding="utf-8")\n'
                    "    matches = VERSION_RE.findall(text)\n"
                    "    errors = []\n"
                    "    if not matches:\n"
                    '        errors.append("No SemVer release heading found (expected: ## [X.Y.Z] - YYYY-MM-DD).")\n'
                    '    return {"ok": len(errors) == 0, "errors": errors, "versions": [m[0] for m in matches]}\n\n\n'
                    "def main() -> int:\n"
                    '    parser = argparse.ArgumentParser(description="Validate CHANGELOG.md headings and ISO dates.")\n'
                    '    parser.add_argument("changelog", help="Path to CHANGELOG.md")\n'
                    '    parser.add_argument("--json", action="store_true", help="Emit structured JSON output")\n'
                    "    args = parser.parse_args()\n"
                    "    res = validate(Path(args.changelog))\n"
                    "    if args.json:\n"
                    "        print(json.dumps(res, indent=2))\n"
                    "    else:\n"
                    '        status = "PASS" if res["ok"] else "FAIL"\n'
                    '        print(f"[{status}] versions={len(res[\'versions\'])} errors={len(res[\'errors\'])}")\n'
                    '        for err in res["errors"]:\n'
                    '            print(f"  - {err}", file=sys.stderr)\n'
                    '    return 0 if res["ok"] else 1\n\n\n'
                    'if __name__ == "__main__":\n'
                    "    sys.exit(main())\n"
                ),
            },
            {
                "path": "references/release-policy.md",
                "load_when": "Read `references/release-policy.md` when deciding whether a change requires a minor vs. major SemVer bump.",
                "content": (
                    "# Release SemVer Policy\n\n"
                    "Load only when classifying ambiguous breaking vs. additive changes.\n\n"
                    "- **MAJOR:** Removed CLI flags, renamed JSON keys, or altered exit codes.\n"
                    "- **MINOR:** New optional flags, new subcommands, or new additive JSON fields.\n"
                    "- **PATCH:** Bug fixes and documentation updates with unchanged contracts.\n"
                ),
            },
        ],
    },
}


def normalize_name(raw: str) -> str:
    cleaned = re.sub(r"[^a-z0-9_-]+", "-", (raw or "").strip().lower())
    cleaned = re.sub(r"-{2,}", "-", cleaned).strip("-_")
    return cleaned or "my-skill"


def title_from_name(name: str) -> str:
    return " ".join(part.capitalize() for part in re.split(r"[-_]+", name) if part) or "My Skill"


def sanitize_description_text(text: str) -> str:
    # Strip angle brackets so XML-strict clients never reject description.
    cleaned = text.replace("<", "").replace(">", "")
    return re.sub(r"\s+", " ", cleaned).strip()


def compose_description(summary: str, trigger_when: str = "", trigger_dont: str = "") -> str:
    parts: list[str] = []
    s = sanitize_description_text(summary)
    if s:
        if not s.endswith((".", "!", "?")):
            s += "."
        parts.append(s)

    w = sanitize_description_text(trigger_when)
    if w:
        if not TRIGGER_WHEN_RE.search(w):
            w = f"Use when {w[0].lower()}{w[1:]}" if len(w) > 1 else f"Use when {w}"
        if not w.endswith((".", "!", "?")):
            w += "."
        parts.append(w)

    d = sanitize_description_text(trigger_dont)
    if d:
        if not TRIGGER_DONT_RE.search(d):
            d = f"Don't use for {d[0].lower()}{d[1:]}" if len(d) > 1 else f"Don't use for {d}"
        if not d.endswith((".", "!", "?")):
            d += "."
        parts.append(d)

    return " ".join(parts).strip()


def format_yaml_description(description: str, width: int = 76) -> list[str]:
    clean = sanitize_description_text(description)
    if not clean:
        return ['description: ""']
    # Always use folded block scalar when long or containing ': ' so YAML parsers never break.
    if len(clean) > 72 or ": " in clean or '"' in clean or "'" in clean:
        wrapped = textwrap.wrap(clean, width=width, break_long_words=False, break_on_hyphens=False)
        return ["description: >-"] + [f"  {line}" for line in wrapped]
    return [f"description: {clean}"]


def validate_bundled_path(raw_path: str) -> str:
    rel = (raw_path or "").strip().replace("\\", "/")
    while rel.startswith("./"):
        rel = rel[2:]
    if not rel or rel.startswith("/") or ".." in Path(rel).parts:
        raise ValueError(f"Unsafe bundled file path: '{raw_path}' (must be a safe relative path).")
    top = Path(rel).parts[0]
    if top not in BUNDLED_DIRS:
        raise ValueError(
            f"Bundled file '{rel}' must live under one of: {', '.join(BUNDLED_DIRS)}/."
        )
    if len(Path(rel).parts) < 2 or rel.endswith("/"):
        raise ValueError(f"Bundled file '{rel}' must include a filename.")
    return rel


def generate_script_template(rel_path: str, load_when: str = "") -> str:
    suffix = Path(rel_path).suffix.lower()
    desc = load_when or f"Deterministic helper script ({Path(rel_path).name})."
    safe_desc = desc.replace('"', "'")
    if suffix == ".py":
        return (
            "#!/usr/bin/env python3\n"
            f'"""{safe_desc}\n\n'
            "Zero external dependencies (Python 3.9+ stdlib only). Non-interactive.\n"
            '"""\n\n'
            "from __future__ import annotations\n\n"
            "import argparse\n"
            "import json\n"
            "import sys\n"
            "from pathlib import Path\n\n\n"
            "def run_check(target: Path) -> dict:\n"
            "    if not target.exists():\n"
            '        return {"ok": False, "target": str(target), "errors": ["Target path does not exist."]}\n'
            '    return {"ok": True, "target": str(target), "errors": []}\n\n\n'
            "def main() -> int:\n"
            f'    parser = argparse.ArgumentParser(description="{safe_desc}")\n'
            '    parser.add_argument("target", help="Target file or directory to inspect")\n'
            '    parser.add_argument("--json", action="store_true", help="Emit JSON output")\n'
            "    args = parser.parse_args()\n"
            "    result = run_check(Path(args.target))\n"
            "    if args.json:\n"
            "        print(json.dumps(result, indent=2))\n"
            "    else:\n"
            '        tag = "PASS" if result["ok"] else "FAIL"\n'
            '        print(f"[{tag}] {result[\'target\']}")\n'
            '        for err in result["errors"]:\n'
            '            print(f"  - {err}", file=sys.stderr)\n'
            '    return 0 if result["ok"] else 1\n\n\n'
            'if __name__ == "__main__":\n'
            "    sys.exit(main())\n"
        )
    if suffix in (".sh", ".bash", ".zsh"):
        return (
            "#!/usr/bin/env bash\n"
            "set -euo pipefail\n\n"
            f"# {safe_desc}\n"
            "# Non-interactive: accepts positional arguments/flags only.\n\n"
            'if [[ "${1:-}" == "--help" || "${1:-}" == "-h" || $# -lt 1 ]]; then\n'
            f'  echo "Usage: $0 <target-path>"\n'
            '  exit $([[ $# -lt 1 ]] && echo 2 || echo 0)\n'
            "fi\n\n"
            'TARGET="$1"\n'
            'if [[ ! -e "$TARGET" ]]; then\n'
            '  echo "Error: target not found: $TARGET" >&2\n'
            "  exit 1\n"
            "fi\n\n"
            'echo "PASS: $TARGET"\n'
        )
    if suffix in (".js", ".mjs", ".cjs", ".ts"):
        return (
            "#!/usr/bin/env node\n"
            f"// {safe_desc}\n"
            "// Non-interactive CLI helper (zero external dependencies).\n\n"
            "import fs from 'node:fs';\n\n"
            "const args = process.argv.slice(2);\n"
            "if (args.includes('--help') || args.includes('-h') || args.length === 0) {\n"
            "  console.log('Usage: node " + rel_path + " <target-path> [--json]');\n"
            "  process.exit(args.length === 0 ? 2 : 0);\n"
            "}\n"
            "const jsonMode = args.includes('--json');\n"
            "const target = args.find(a => !a.startsWith('-'));\n"
            "const exists = Boolean(target && fs.existsSync(target));\n"
            "const payload = { ok: exists, target, errors: exists ? [] : ['Target path does not exist.'] };\n"
            "if (jsonMode) console.log(JSON.stringify(payload, null, 2));\n"
            "else console.log(`[${payload.ok ? 'PASS' : 'FAIL'}] ${target}`);\n"
            "process.exit(payload.ok ? 0 : 1);\n"
        )
    return f"# {Path(rel_path).name}\n\n{desc}\n"


def generate_reference_template(rel_path: str, load_when: str = "") -> str:
    stem = Path(rel_path).stem
    heading = title_from_name(stem)
    condition = load_when or f"Load `{rel_path}` only when its specific scenario applies."
    return (
        f"# {heading}\n\n"
        f"{condition}\n\n"
        "## Rules & Details\n\n"
        "- Replace this placeholder with concrete domain rules, error codes, or examples.\n"
    )


def normalize_spec(raw: dict[str, Any]) -> dict[str, Any]:
    name = normalize_name(raw.get("name", "my-skill"))
    title = (raw.get("title") or "").strip() or title_from_name(name)
    summary = (raw.get("summary") or "").strip()
    trigger_when = (raw.get("trigger_when") or "").strip()
    trigger_dont = (raw.get("trigger_dont") or "").strip()
    purpose = (raw.get("purpose") or "").strip()
    control_mode = raw.get("control_mode", "calibrated")
    if control_mode not in ("calibrated", "prescriptive", "flexible"):
        control_mode = "calibrated"

    steps: list[dict[str, str]] = []
    for st in raw.get("steps") or []:
        if isinstance(st, str):
            t, d = (st.split("::", 1) + [""])[:2]
            steps.append({"title": t.strip(), "detail": d.strip()})
        elif isinstance(st, dict):
            t = str(st.get("title", "")).strip()
            d = str(st.get("detail", "")).strip()
            if t or d:
                steps.append({"title": t, "detail": d})

    gotchas: list[dict[str, str]] = []
    for g in raw.get("gotchas") or []:
        if isinstance(g, str):
            t, d = (g.split("::", 1) + [""])[:2]
            gotchas.append({"title": t.strip(), "detail": d.strip()})
        elif isinstance(g, dict):
            t = str(g.get("title", "")).strip()
            d = str(g.get("detail", "")).strip()
            if t or d:
                gotchas.append({"title": t, "detail": d})

    vloop_raw = raw.get("validation_loop") or {}
    validation_loop = {
        "enabled": bool(vloop_raw.get("enabled", False)),
        "mode": vloop_raw.get("mode", "validate") if vloop_raw.get("mode") in ("validate", "plan-validate-execute") else "validate",
        "command": str(vloop_raw.get("command", "")).strip(),
        "criteria": str(vloop_raw.get("criteria", "")).strip(),
    }

    tpl_raw = raw.get("output_template") or {}
    output_template = {
        "enabled": bool(tpl_raw.get("enabled", False)),
        "language": str(tpl_raw.get("language", "markdown")).strip() or "markdown",
        "content": str(tpl_raw.get("content", "")).rstrip(),
    }

    bundled_files: list[dict[str, str]] = []
    seen_paths: set[str] = set()
    for bf in raw.get("bundled_files") or []:
        if not isinstance(bf, dict):
            continue
        rel = validate_bundled_path(str(bf.get("path", "")))
        if rel in seen_paths:
            continue
        seen_paths.add(rel)
        load_when = str(bf.get("load_when", "")).strip()
        if not load_when:
            if rel.startswith("scripts/"):
                load_when = f"Run `{rel}` when deterministic verification is required."
            elif rel.startswith("assets/"):
                load_when = f"Use `{rel}` as the base template when generating output."
            else:
                load_when = f"Read `{rel}` when its domain condition applies."
        content = bf.get("content")
        if content is None or str(content).strip() == "":
            if rel.startswith("scripts/"):
                content = generate_script_template(rel, load_when)
            else:
                content = generate_reference_template(rel, load_when)
        bundled_files.append({
            "path": rel,
            "load_when": load_when,
            "content": str(content),
        })

    return {
        "name": name,
        "title": title,
        "summary": summary,
        "trigger_when": trigger_when,
        "trigger_dont": trigger_dont,
        "purpose": purpose,
        "control_mode": control_mode,
        "include_checklist": bool(raw.get("include_checklist", False)),
        "steps": steps,
        "validation_loop": validation_loop,
        "output_template": output_template,
        "gotchas": gotchas,
        "bundled_files": bundled_files,
    }


def render_skill_md(spec: dict[str, Any]) -> str:
    norm = normalize_spec(spec)
    description = compose_description(norm["summary"], norm["trigger_when"], norm["trigger_dont"])

    lines: list[str] = ["---", f"name: {norm['name']}"]
    lines.extend(format_yaml_description(description))
    lines.append("---")
    lines.append("")
    lines.append(f"# {norm['title']}")
    lines.append("")

    lead = norm["purpose"] or norm["summary"]
    if lead:
        lines.append(lead)
        lines.append("")

    if norm["steps"]:
        lines.append("## Workflow")
        lines.append("")
        for idx, step in enumerate(norm["steps"], start=1):
            prefix = "- [ ]" if norm["include_checklist"] else f"{idx}."
            if step["title"] and step["detail"]:
                lines.append(f"{prefix} **{step['title']}** — {step['detail']}")
            elif step["title"]:
                lines.append(f"{prefix} **{step['title']}**")
            else:
                lines.append(f"{prefix} {step['detail']}")
        lines.append("")

    vloop = norm["validation_loop"]
    if vloop["enabled"] and (vloop["command"] or vloop["criteria"]):
        heading = "## Plan-Validate-Execute Gate" if vloop["mode"] == "plan-validate-execute" else "## Verification"
        lines.append(heading)
        lines.append("")
        if vloop["mode"] == "plan-validate-execute":
            lines.append("Validate the structured plan before mutating files or external state:")
            lines.append("")
        if vloop["command"]:
            lines.append("```bash")
            lines.append(vloop["command"])
            lines.append("```")
            lines.append("")
        if vloop["criteria"]:
            lines.append(f"- **Pass criteria:** {vloop['criteria']}")
            lines.append("")

    if norm["bundled_files"]:
        lines.append("## Bundled Resources")
        lines.append("")
        for bf in norm["bundled_files"]:
            rel = bf["path"]
            lw = bf["load_when"]
            if rel in lw:
                lines.append(f"- {lw}")
            else:
                lines.append(f"- [`{rel}`]({rel}) — {lw}")
        lines.append("")

    tpl = norm["output_template"]
    if tpl["enabled"] and tpl["content"]:
        lines.append("## Output Template")
        lines.append("")
        lines.append(f"```{tpl['language']}")
        lines.append(tpl["content"])
        lines.append("```")
        lines.append("")

    if norm["gotchas"]:
        lines.append("## Gotchas")
        lines.append("")
        for g in norm["gotchas"]:
            if g["title"] and g["detail"]:
                lines.append(f"- **{g['title']}:** {g['detail']}")
            elif g["title"]:
                lines.append(f"- **{g['title']}**")
            else:
                lines.append(f"- {g['detail']}")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def build_bundle(spec: dict[str, Any]) -> dict[str, str]:
    norm = normalize_spec(spec)
    bundle: dict[str, str] = {"SKILL.md": render_skill_md(norm)}
    for bf in norm["bundled_files"]:
        bundle[bf["path"]] = bf["content"] if bf["content"].endswith("\n") else bf["content"] + "\n"
    return bundle


# ---------------------------------------------------------------------------
# Built-in Deterministic Self-Audit (Parity with Agent Skill Auditor)
# ---------------------------------------------------------------------------

def _parse_frontmatter(text: str) -> tuple[dict[str, str], str, list[dict[str, str]]]:
    issues: list[dict[str, str]] = []
    if not text.startswith("---\n") and not text.startswith("---\r\n"):
        issues.append({
            "severity": "error",
            "category": "frontmatter",
            "code": "MISSING_FRONTMATTER",
            "message": "SKILL.md must start with YAML frontmatter ('---').",
        })
        return {}, text, issues

    lines = text.splitlines()
    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        issues.append({
            "severity": "error",
            "category": "frontmatter",
            "code": "UNCLOSED_FRONTMATTER",
            "message": "Opening frontmatter '---' has no closing '---'.",
        })
        return {}, text, issues

    fm_lines = lines[1:end_idx]
    body = "\n".join(lines[end_idx + 1 :])
    fields: dict[str, str] = {}
    i = 0
    while i < len(fm_lines):
        raw = fm_lines[i]
        if not raw.strip() or raw.lstrip().startswith("#"):
            i += 1
            continue
        m = re.match(r"^([A-Za-z0-9_-]+)\s*:\s*(.*)$", raw)
        if not m:
            i += 1
            continue
        key, val = m.group(1), m.group(2).strip()
        if val in (">", ">-", "|", "|-"):
            block: list[str] = []
            i += 1
            while i < len(fm_lines) and (
                fm_lines[i].startswith(" ") or fm_lines[i].startswith("\t") or fm_lines[i].strip() == ""
            ):
                block.append(fm_lines[i].strip())
                i += 1
            fields[key] = " ".join(p for p in block if p)
            continue
        if val and not ((val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'"))):
            if ": " in val:
                issues.append({
                    "severity": "error",
                    "category": "frontmatter",
                    "code": "UNQUOTED_COLON",
                    "message": f"Frontmatter '{key}' contains unquoted ': ' which breaks YAML parsers.",
                })
        fields[key] = val.strip("\"'")
        i += 1
    return fields, body, issues


def _find_dense_paragraphs(body: str) -> list[dict[str, Any]]:
    prose = re.sub(r"```[\s\S]*?```", "", body)
    dense: list[dict[str, Any]] = []
    for chunk in re.split(r"\n\s*\n", prose):
        blocks: list[str] = []
        current: list[str] = []
        for raw_line in chunk.splitlines():
            stripped = raw_line.strip()
            if not stripped:
                continue
            if re.match(r"^(?:[-*+]\s+|\d+\.\s+)", stripped):
                if current:
                    blocks.append(" ".join(current))
                current = [stripped]
            else:
                current.append(stripped)
        if current:
            blocks.append(" ".join(current))
        for block in blocks:
            if not block or block.startswith(("#", "|", ">", "---")):
                continue
            words = block.split()
            if len(words) >= 80:
                dense.append({"words": len(words), "preview": " ".join(words[:12]) + "..."})
    return dense


def self_audit_bundle(name: str, bundle: dict[str, str]) -> dict[str, Any]:
    text = bundle.get("SKILL.md", "")
    line_count = len(text.splitlines())
    est_tokens = max(1, len(text) // 4) if text else 0
    issues: list[dict[str, str]] = []

    if line_count > 500:
        issues.append({"severity": "error", "category": "budget", "code": "OVER_LINE_LIMIT", "message": f"SKILL.md is {line_count} lines (recommended max: 500)."})
    elif line_count > 400:
        issues.append({"severity": "warning", "category": "budget", "code": "NEAR_LINE_LIMIT", "message": f"SKILL.md is {line_count} lines (approaching 500-line guideline)."})

    if est_tokens > 5000:
        issues.append({"severity": "error", "category": "budget", "code": "OVER_TOKEN_LIMIT", "message": f"SKILL.md is ~{est_tokens} tokens (recommended max: 5,000)."})
    elif est_tokens > 4000:
        issues.append({"severity": "warning", "category": "budget", "code": "NEAR_TOKEN_LIMIT", "message": f"SKILL.md is ~{est_tokens} tokens (approaching 5,000-token guideline)."})

    fields, body, fm_issues = _parse_frontmatter(text)
    issues.extend(fm_issues)

    fm_name = fields.get("name", "").strip()
    desc = fields.get("description", "").strip()
    if not fm_name:
        issues.append({"severity": "error", "category": "frontmatter", "code": "MISSING_NAME", "message": "Frontmatter is missing required 'name' field."})
    else:
        if not NAME_RE.match(fm_name):
            issues.append({"severity": "warning", "category": "frontmatter", "code": "INVALID_NAME_FORMAT", "message": f"Skill name '{fm_name}' should be lowercase alphanumeric with hyphens."})
        if name and name != fm_name:
            issues.append({"severity": "warning", "category": "frontmatter", "code": "NAME_DIR_MISMATCH", "message": f"Skill name '{fm_name}' does not match folder '{name}'."})

    if not desc:
        issues.append({"severity": "error", "category": "trigger", "code": "MISSING_DESCRIPTION", "message": "Frontmatter is missing required 'description' field."})
    else:
        if "<" in desc or ">" in desc:
            issues.append({"severity": "warning", "category": "trigger", "code": "ANGLE_BRACKETS_IN_DESC", "message": "Description contains '<' or '>'."})
        if len(desc) < 40:
            issues.append({"severity": "warning", "category": "trigger", "code": "SHORT_DESCRIPTION", "message": f"Description is brief ({len(desc)} chars); include what it does and when to trigger."})
        if not TRIGGER_WHEN_RE.search(desc):
            issues.append({"severity": "info", "category": "trigger", "code": "MISSING_TRIGGER_WHEN", "message": "Description does not explicitly state when to activate ('Use when...')."})
        if not TRIGGER_DONT_RE.search(desc):
            issues.append({"severity": "info", "category": "trigger", "code": "MISSING_TRIGGER_BOUNDARY", "message": "Description has no negative boundary ('Don't use for...')."})

    bundled_files = sorted(k for k in bundle.keys() if k != "SKILL.md")
    orphaned_files: list[str] = []
    for rel in bundled_files:
        if rel not in body and Path(rel).name not in body:
            orphaned_files.append(rel)
            issues.append({"severity": "error", "category": "progressive_disclosure", "code": "ORPHANED_FILE", "message": f"Bundled file '{rel}' is never mentioned in SKILL.md."})

    referenced = sorted({m.group(0).lstrip("./").rstrip(".,:;)`'\"") for m in REF_PATTERN.finditer(body)})
    broken_links: list[str] = []
    for ref in referenced:
        if ref.endswith("/"):
            continue
        if ref not in bundle:
            broken_links.append(ref)
            issues.append({"severity": "error", "category": "progressive_disclosure", "code": "BROKEN_LINK", "message": f"SKILL.md references '{ref}', which is not in the generated bundle."})

    for m in VAGUE_REF_RE.finditer(body):
        line_start = body.rfind("\n", 0, m.start()) + 1
        prefix = body[line_start : m.start()].lower()
        if re.search(r"\b(?:never|avoid|don'?t|not)\b", prefix):
            continue
        issues.append({"severity": "warning", "category": "progressive_disclosure", "code": "VAGUE_REFERENCE_TRIGGER", "message": "Found generic directory pointer; state the exact condition for loading each file."})
        break

    for rel in bundled_files:
        if not rel.startswith("scripts/"):
            continue
        script_text = bundle[rel]
        suffix = Path(rel).suffix.lower()
        if suffix == ".py":
            try:
                tree = ast.parse(script_text)
                has_input = any(
                    isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "input"
                    for node in ast.walk(tree)
                )
            except SyntaxError:
                has_input = False
            if has_input:
                issues.append({"severity": "warning", "category": "scripts", "code": "INTERACTIVE_SCRIPT", "message": f"Script '{rel}' calls Python input()."})
        elif suffix in (".sh", ".bash", ".zsh"):
            if any(SHELL_INTERACTIVE_RE.search(ln) for ln in script_text.splitlines() if not ln.lstrip().startswith("#")):
                issues.append({"severity": "warning", "category": "scripts", "code": "INTERACTIVE_SCRIPT", "message": f"Script '{rel}' uses shell 'read -p'."})
        elif suffix in (".js", ".mjs", ".cjs", ".ts"):
            if any(JS_INTERACTIVE_RE.search(ln) for ln in script_text.splitlines() if not ln.lstrip().startswith("//")):
                issues.append({"severity": "warning", "category": "scripts", "code": "INTERACTIVE_SCRIPT", "message": f"Script '{rel}' uses readline.createInterface."})

    for pat, msg in FILLER_PATTERNS:
        if pat.search(body):
            issues.append({"severity": "warning", "category": "context_economy", "code": "GENERIC_FILLER", "message": msg})

    dense_paragraphs = _find_dense_paragraphs(body)
    for dp in dense_paragraphs:
        issues.append({"severity": "warning", "category": "scannability", "code": "DENSE_PROSE_WALL", "message": f"Dense paragraph ({dp['words']} words) starting with \"{dp['preview']}\"."})

    has_gotchas = bool(GOTCHA_HEADING_RE.search(body))
    has_validation = bool(VALIDATION_RE.search(body))
    if not has_gotchas:
        issues.append({"severity": "info", "category": "failure_defenses", "code": "NO_GOTCHAS_SECTION", "message": "No dedicated Gotchas / Pitfalls section found."})

    codes = {i["code"] for i in issues}
    filler_hits = sum(1 for i in issues if i["code"] == "GENERIC_FILLER")
    rubric = {
        "trigger_description": (
            "Weak" if {"MISSING_DESCRIPTION", "MISSING_FRONTMATTER", "UNCLOSED_FRONTMATTER", "UNQUOTED_COLON"} & codes
            else "Moderate" if {"SHORT_DESCRIPTION", "ANGLE_BRACKETS_IN_DESC", "MISSING_TRIGGER_WHEN"} & codes or ("MISSING_TRIGGER_BOUNDARY" in codes and len(desc) < 120)
            else "Strong"
        ),
        "real_expertise": "Weak" if filler_hits >= 2 else "Moderate" if filler_hits == 1 else "Strong",
        "context_economy": (
            "Weak" if {"OVER_LINE_LIMIT", "OVER_TOKEN_LIMIT"} & codes
            else "Moderate" if {"NEAR_LINE_LIMIT", "NEAR_TOKEN_LIMIT"} & codes or filler_hits >= 1
            else "Strong"
        ),
        "progressive_disclosure": (
            "N/A" if len(bundled_files) == 0 and line_count <= 300 and "BROKEN_LINK" not in codes
            else "Weak" if {"ORPHANED_FILE", "BROKEN_LINK"} & codes
            else "Moderate" if "VAGUE_REFERENCE_TRIGGER" in codes or (len(bundled_files) == 0 and line_count > 300)
            else "Strong"
        ),
        "calibrated_control": "Moderate" if "INTERACTIVE_SCRIPT" in codes else "Strong",
        "failure_defenses": "Strong" if (has_gotchas and has_validation) else "Moderate" if (has_gotchas or has_validation) else "Weak",
        "structural_fitness": "Weak" if len(dense_paragraphs) >= 2 else "Moderate" if len(dense_paragraphs) == 1 else "Strong",
    }

    err_count = sum(1 for i in issues if i["severity"] == "error")
    warn_count = sum(1 for i in issues if i["severity"] == "warning")
    if err_count > 0:
        readiness = "High-Impact Defects"
    elif warn_count > 0 or "Weak" in rubric.values():
        readiness = "Needs Refinement"
    else:
        readiness = "Ship Ready"

    return {
        "name": fm_name or name,
        "ok": err_count == 0,
        "readiness": readiness,
        "stats": {
            "lines": line_count,
            "estimated_tokens": est_tokens,
            "bundled_files": bundled_files,
            "orphaned_files": orphaned_files,
            "broken_links": broken_links,
            "dense_paragraphs": dense_paragraphs,
            "has_gotchas": has_gotchas,
            "has_validation": has_validation,
        },
        "rubric": rubric,
        "issues": issues,
    }


def write_skill_dir(spec: dict[str, Any], output_root: Path, force: bool = False, dry_run: bool = False) -> dict[str, Any]:
    norm = normalize_spec(spec)
    bundle = build_bundle(norm)
    audit = self_audit_bundle(norm["name"], bundle)

    skill_dir = (output_root.expanduser().resolve() / norm["name"]).resolve()
    if (skill_dir / "SKILL.md").exists() and not force and not dry_run:
        raise FileExistsError(f"Target already exists: {skill_dir / 'SKILL.md'} (pass --force to overwrite).")

    written: list[str] = []
    for rel, content in bundle.items():
        dest = (skill_dir / rel).resolve()
        # Strict containment check
        dest.relative_to(skill_dir)
        written.append(str(dest))
        if not dry_run:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(content, encoding="utf-8")

    return {
        "skill_dir": str(skill_dir),
        "dry_run": dry_run,
        "files": sorted(bundle.keys()),
        "written_paths": written,
        "audit": audit,
        "bundle": bundle,
    }


def write_skill_zip(spec: dict[str, Any], zip_path: Path, force: bool = False, dry_run: bool = False) -> dict[str, Any]:
    norm = normalize_spec(spec)
    bundle = build_bundle(norm)
    audit = self_audit_bundle(norm["name"], bundle)

    target = zip_path.expanduser().resolve()
    if target.exists() and not force and not dry_run:
        raise FileExistsError(f"ZIP already exists: {target} (pass --force to overwrite).")

    archive_members = [f"{norm['name']}/{rel}" for rel in sorted(bundle.keys())]
    if not dry_run:
        target.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for rel in sorted(bundle.keys()):
                zf.writestr(f"{norm['name']}/{rel}", bundle[rel].encode("utf-8"))

    return {
        "zip_path": str(target),
        "dry_run": dry_run,
        "files": archive_members,
        "audit": audit,
        "bundle": bundle,
    }


def _spec_from_args(args: argparse.Namespace) -> dict[str, Any]:
    if args.from_spec:
        if args.from_spec == "-":
            spec = json.load(sys.stdin)
        else:
            spec = json.loads(Path(args.from_spec).expanduser().read_text(encoding="utf-8"))
    elif args.archetype:
        spec = copy.deepcopy(ARCHETYPES[args.archetype])
    else:
        spec = {
            "name": args.name or "my-skill",
            "title": args.title or "",
            "summary": args.summary or "",
            "trigger_when": args.when or "",
            "trigger_dont": args.dont_use or "",
            "purpose": args.purpose or "",
            "control_mode": args.control_mode or "calibrated",
            "include_checklist": bool(args.checklist),
            "steps": [],
            "validation_loop": {"enabled": False, "mode": "validate", "command": "", "criteria": ""},
            "output_template": {"enabled": False, "language": "markdown", "content": ""},
            "gotchas": [],
            "bundled_files": [],
        }

    # Allow CLI overrides on top of archetype / spec
    if args.name:
        spec["name"] = args.name
    if args.title:
        spec["title"] = args.title
    if args.summary:
        spec["summary"] = args.summary
    if args.when:
        spec["trigger_when"] = args.when
    if args.dont_use:
        spec["trigger_dont"] = args.dont_use
    if args.purpose:
        spec["purpose"] = args.purpose
    if args.control_mode:
        spec["control_mode"] = args.control_mode
    if args.checklist:
        spec["include_checklist"] = True

    if args.step:
        spec.setdefault("steps", [])
        for raw_step in args.step:
            t, d = (raw_step.split("::", 1) + [""])[:2]
            spec["steps"].append({"title": t.strip(), "detail": d.strip()})

    if args.gotcha:
        spec.setdefault("gotchas", [])
        for raw_g in args.gotcha:
            t, d = (raw_g.split("::", 1) + [""])[:2]
            spec["gotchas"].append({"title": t.strip(), "detail": d.strip()})

    if args.validate_cmd or args.validate_criteria or args.plan_validate_execute:
        vl = spec.setdefault("validation_loop", {})
        vl["enabled"] = True
        if args.plan_validate_execute:
            vl["mode"] = "plan-validate-execute"
        elif "mode" not in vl:
            vl["mode"] = "validate"
        if args.validate_cmd:
            vl["command"] = args.validate_cmd
        if args.validate_criteria:
            vl["criteria"] = args.validate_criteria

    for kind_list in (args.reference or [], args.script or [], args.asset or []):
        spec.setdefault("bundled_files", [])
        for item in kind_list:
            rel, cond = (item.split("::", 1) + [""])[:2]
            spec["bundled_files"].append({"path": rel.strip(), "load_when": cond.strip(), "content": ""})

    return normalize_spec(spec)


def render_terminal_summary(result: dict[str, Any]) -> str:
    audit = result["audit"]
    st = audit["stats"]
    mode = "DRY-RUN" if result.get("dry_run") else "BUILT"
    lines = [
        f"[{mode}] {audit['name']} — {audit['readiness']}",
        f"  Lines: {st['lines']}/500 | Est. tokens: ~{st['estimated_tokens']}/5000 | Bundled: {len(st['bundled_files'])} | Orphans: {len(st['orphaned_files'])}",
    ]
    if "skill_dir" in result:
        lines.append(f"  Target dir: {result['skill_dir']}")
    if "zip_path" in result:
        lines.append(f"  ZIP output: {result['zip_path']}")
    lines.append("  Files:")
    for f in result["files"]:
        lines.append(f"    - {f}")
    if audit["issues"]:
        lines.append("  Self-Audit Findings:")
        for iss in audit["issues"]:
            lines.append(f"    - [{iss['severity'].upper()}] {iss['code']}: {iss['message']}")
    else:
        lines.append("  Self-Audit Findings: none (clean)")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build and self-audit focused Agent Skills (SKILL.md + optional bundled resources)."
    )
    parser.add_argument("--archetype", choices=sorted(ARCHETYPES.keys()), help="Start from a curated best-practice archetype.")
    parser.add_argument("--from-spec", help="Path to a JSON skill spec (or '-' for stdin).")
    parser.add_argument("--name", help="Skill name (lowercase hyphenated; also folder name).")
    parser.add_argument("--title", help="Human-readable heading for SKILL.md.")
    parser.add_argument("--summary", help="Concise description of what the skill does.")
    parser.add_argument("--when", help="When to activate this skill (natural user phrases).")
    parser.add_argument("--dont-use", dest="dont_use", help="Negative trigger boundary (Don't use for...).")
    parser.add_argument("--purpose", help="Short lead instruction paragraph in SKILL.md.")
    parser.add_argument("--control-mode", choices=("calibrated", "prescriptive", "flexible"), help="Control calibration profile.")
    parser.add_argument("--checklist", action="store_true", help="Render workflow steps as a Markdown checklist (- [ ]).")
    parser.add_argument("--step", action="append", help="Workflow step in 'Title::Detail' format (repeatable).")
    parser.add_argument("--gotcha", action="append", help="Gotcha bullet in 'Title::Detail' format (repeatable).")
    parser.add_argument("--validate-cmd", help="Verification command for the validation loop.")
    parser.add_argument("--validate-criteria", help="Pass criteria for the validation loop.")
    parser.add_argument("--plan-validate-execute", action="store_true", help="Use plan-validate-execute gate wording.")
    parser.add_argument("--reference", action="append", help="Bundled reference in 'references/file.md::Read when...' format (repeatable).")
    parser.add_argument("--script", action="append", help="Bundled script in 'scripts/tool.py::Run when...' format (repeatable).")
    parser.add_argument("--asset", action="append", help="Bundled asset in 'assets/tpl.md::Use when...' format (repeatable).")
    parser.add_argument("--output-dir", help="Parent directory where <skill-name>/ will be written.")
    parser.add_argument("--zip", dest="zip_path", help="Write the skill bundle to a .zip archive.")
    parser.add_argument("--dry-run", action="store_true", help="Validate and preview without writing files to disk.")
    parser.add_argument("--force", action="store_true", help="Overwrite existing SKILL.md or ZIP archive.")
    parser.add_argument("--export-spec", action="store_true", help="Print the normalized JSON spec and exit.")
    parser.add_argument("--format", choices=("terminal", "json", "markdown"), default="terminal", help="Output format (default: terminal).")
    parser.add_argument("--strict", action="store_true", help="Exit non-zero if self-audit readiness is not 'Ship Ready'.")
    parser.add_argument("--list-archetypes", action="store_true", help="List available archetypes and exit.")

    args = parser.parse_args(argv)

    if args.list_archetypes:
        for key, tpl in ARCHETYPES.items():
            print(f"{key:12s}  {tpl['name']} — {tpl['summary']}")
        return 0

    if not args.archetype and not args.from_spec and not args.name:
        parser.error("Provide at least --archetype, --from-spec, or --name.")

    try:
        spec = _spec_from_args(args)
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if args.export_spec:
        print(json.dumps(spec, indent=2))
        return 0

    try:
        if args.zip_path:
            result = write_skill_zip(spec, Path(args.zip_path), force=args.force, dry_run=args.dry_run)
        elif args.output_dir:
            result = write_skill_dir(spec, Path(args.output_dir), force=args.force, dry_run=args.dry_run)
        else:
            bundle = build_bundle(spec)
            audit = self_audit_bundle(spec["name"], bundle)
            result = {
                "dry_run": True,
                "files": sorted(bundle.keys()),
                "audit": audit,
                "bundle": bundle,
            }
    except (FileExistsError, ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if args.format == "json":
        out = {k: v for k, v in result.items() if k != "bundle"}
        print(json.dumps(out, indent=2))
    elif args.format == "markdown":
        print(result["bundle"]["SKILL.md"], end="")
    else:
        print(render_terminal_summary(result))

    audit = result["audit"]
    if args.strict:
        return 0 if audit["readiness"] == "Ship Ready" else 1
    return 0 if audit["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
