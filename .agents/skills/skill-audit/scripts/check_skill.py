#!/usr/bin/env python3
"""Deterministic structural linter for Agent Skills (SKILL.md + bundled files).

Zero external dependencies (Python 3 stdlib only). Non-interactive.
Checks line/token budget, YAML frontmatter hygiene, orphaned bundled files,
broken relative links, and interactive prompts in bundled scripts.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path
from typing import Any

BUNDLED_DIRS = ("references", "scripts", "assets", "examples", "resources")
REF_PATTERN = re.compile(
    r"(?:(?:\./)?(?:references|scripts|assets|examples|resources)/[A-Za-z0-9._/\-]+)"
)
SHELL_INTERACTIVE_RE = re.compile(r"\bread\s+-[a-zA-Z]*p\b")
JS_INTERACTIVE_RE = re.compile(r"\breadline\.createInterface\b")
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")


def parse_frontmatter(text: str) -> tuple[dict[str, str], str, list[dict[str, str]]]:
    issues: list[dict[str, str]] = []
    if not text.startswith("---\n") and not text.startswith("---\r\n"):
        issues.append({"severity": "error", "code": "MISSING_FRONTMATTER", "message": "SKILL.md must start with YAML frontmatter ('---')."})
        return {}, text, issues

    lines = text.splitlines()
    end_idx = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end_idx = i
            break

    if end_idx is None:
        issues.append({"severity": "error", "code": "UNCLOSED_FRONTMATTER", "message": "YAML frontmatter opening '---' has no closing '---'."})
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
            while i < len(fm_lines) and (fm_lines[i].startswith(" ") or fm_lines[i].startswith("\t") or fm_lines[i].strip() == ""):
                block.append(fm_lines[i].strip())
                i += 1
            fields[key] = " ".join(part for part in block if part)
            continue

        # Single-line scalar check for unquoted ': ' inside value
        if val and not ((val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'"))):
            if ": " in val:
                issues.append({
                    "severity": "error",
                    "code": "UNQUOTED_COLON",
                    "message": f"Frontmatter '{key}' contains unquoted ': ' which breaks strict YAML parsers; quote it or use '>-'.",
                })
        fields[key] = val.strip("\"'")
        i += 1

    return fields, body, issues


def lint_skill(target: Path) -> dict[str, Any]:
    if target.is_file() and target.name == "SKILL.md":
        skill_dir = target.parent
        skill_md = target
    else:
        skill_dir = target
        skill_md = skill_dir / "SKILL.md"

    issues: list[dict[str, str]] = []
    if not skill_md.is_file():
        return {
            "skill_dir": str(skill_dir),
            "ok": False,
            "stats": {},
            "issues": [{"severity": "error", "code": "MISSING_SKILL_MD", "message": f"SKILL.md not found at {skill_md}"}],
        }

    text = skill_md.read_text(encoding="utf-8")
    line_count = len(text.splitlines())
    est_tokens = max(1, len(text) // 4)

    # Budget checks
    if line_count > 500:
        issues.append({"severity": "error", "code": "OVER_LINE_LIMIT", "message": f"SKILL.md is {line_count} lines (recommended max: 500). Move detail into references/."})
    elif line_count > 400:
        issues.append({"severity": "warning", "code": "NEAR_LINE_LIMIT", "message": f"SKILL.md is {line_count} lines (approaching 500-line recommendation)."})

    if est_tokens > 5000:
        issues.append({"severity": "error", "code": "OVER_TOKEN_LIMIT", "message": f"SKILL.md is ~{est_tokens} tokens (recommended max: 5,000)."})
    elif est_tokens > 4000:
        issues.append({"severity": "warning", "code": "NEAR_TOKEN_LIMIT", "message": f"SKILL.md is ~{est_tokens} tokens (approaching 5,000-token recommendation)."})

    # Frontmatter checks
    fields, body, fm_issues = parse_frontmatter(text)
    issues.extend(fm_issues)

    name = fields.get("name", "").strip()
    desc = fields.get("description", "").strip()

    if not name:
        issues.append({"severity": "error", "code": "MISSING_NAME", "message": "Frontmatter is missing required 'name' field."})
    else:
        if not NAME_RE.match(name):
            issues.append({"severity": "warning", "code": "INVALID_NAME_FORMAT", "message": f"Skill name '{name}' should be lowercase alphanumeric with hyphens."})
        if skill_dir.name and skill_dir.name != name:
            issues.append({"severity": "warning", "code": "NAME_DIR_MISMATCH", "message": f"Skill name '{name}' does not match directory name '{skill_dir.name}'."})

    if not desc:
        issues.append({"severity": "error", "code": "MISSING_DESCRIPTION", "message": "Frontmatter is missing required 'description' field."})
    else:
        if "<" in desc or ">" in desc:
            issues.append({"severity": "warning", "code": "ANGLE_BRACKETS_IN_DESC", "message": "Description contains '<' or '>' (rejected as XML-like tags by some clients)."})
        if len(desc) < 40:
            issues.append({"severity": "warning", "code": "SHORT_DESCRIPTION", "message": f"Description is very short ({len(desc)} chars); ensure it states both what the skill does and when to trigger it."})

    # Bundled files & progressive disclosure checks
    bundled_files: list[str] = []
    for sub in BUNDLED_DIRS:
        sub_path = skill_dir / sub
        if sub_path.is_dir():
            for p in sorted(sub_path.rglob("*")):
                rel_path = p.relative_to(skill_dir)
                if p.is_file() and not any(part.startswith(".") or part == "__pycache__" for part in rel_path.parts):
                    bundled_files.append(rel_path.as_posix())

    orphaned_files: list[str] = []
    for rel in bundled_files:
        if rel not in body and Path(rel).name not in body:
            orphaned_files.append(rel)
            issues.append({
                "severity": "error",
                "code": "ORPHANED_FILE",
                "message": f"Bundled file '{rel}' is never referenced in SKILL.md (invisible to progressive disclosure).",
            })

    # Broken relative links in SKILL.md
    referenced = sorted({m.group(0).lstrip("./").rstrip(".,:;)`'\"") for m in REF_PATTERN.finditer(body)})
    broken_links: list[str] = []
    for ref in referenced:
        if ref.endswith("/"):
            continue
        if not (skill_dir / ref).exists():
            broken_links.append(ref)
            issues.append({
                "severity": "error",
                "code": "BROKEN_LINK",
                "message": f"SKILL.md references '{ref}', which does not exist in {skill_dir}.",
            })

    # Interactive prompt scan in bundled scripts (language-aware to avoid false positives)
    for rel in bundled_files:
        if not rel.startswith("scripts/"):
            continue
        script_path = skill_dir / rel
        try:
            script_text = script_path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        suffix = script_path.suffix.lower()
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
                issues.append({
                    "severity": "warning",
                    "code": "INTERACTIVE_SCRIPT",
                    "message": f"Script '{rel}' calls Python input(); agent shells are non-interactive.",
                })
        elif suffix in (".sh", ".bash", ".zsh"):
            if any(SHELL_INTERACTIVE_RE.search(ln) for ln in script_text.splitlines() if not ln.lstrip().startswith("#")):
                issues.append({
                    "severity": "warning",
                    "code": "INTERACTIVE_SCRIPT",
                    "message": f"Script '{rel}' uses interactive shell 'read -p'; agent shells are non-interactive.",
                })
        elif suffix in (".js", ".mjs", ".cjs", ".ts"):
            if any(JS_INTERACTIVE_RE.search(ln) for ln in script_text.splitlines() if not ln.lstrip().startswith("//")):
                issues.append({
                    "severity": "warning",
                    "code": "INTERACTIVE_SCRIPT",
                    "message": f"Script '{rel}' uses Node readline.createInterface; agent shells are non-interactive.",
                })

    has_errors = any(i["severity"] == "error" for i in issues)
    return {
        "skill_dir": str(skill_dir),
        "name": name or None,
        "ok": not has_errors,
        "stats": {
            "lines": line_count,
            "estimated_tokens": est_tokens,
            "bundled_files": bundled_files,
            "orphaned_files": orphaned_files,
            "broken_links": broken_links,
        },
        "issues": issues,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Lint an Agent Skill directory for structural and progressive-disclosure issues.")
    parser.add_argument("path", help="Path to a skill directory (containing SKILL.md) or directly to SKILL.md.")
    parser.add_argument("--json", action="store_true", help="Emit JSON output.")
    args = parser.parse_args()

    result = lint_skill(Path(args.path).expanduser().resolve())

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        status = "PASS" if result["ok"] else "FAIL"
        stats = result["stats"]
        print(f"[{status}] {result.get('name') or result['skill_dir']}")
        if stats:
            print(
                f"  Lines: {stats['lines']} | Est. tokens: ~{stats['estimated_tokens']} | "
                f"Bundled files: {len(stats['bundled_files'])}"
            )
        if not result["issues"]:
            print("  No structural issues found.")
        else:
            for item in result["issues"]:
                print(f"  - [{item['severity'].upper()}] {item['code']}: {item['message']}")

    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
