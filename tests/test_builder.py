import ast
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import skill_builder  # noqa: E402


class SkillBuilderTests(unittest.TestCase):
    def test_all_archetypes_build_ship_ready_skills(self):
        for key, tpl in skill_builder.ARCHETYPES.items():
            with self.subTest(archetype=key):
                bundle = skill_builder.build_bundle(tpl)
                audit = skill_builder.self_audit_bundle(tpl["name"], bundle)
                self.assertTrue(audit["ok"], f"{key} had errors: {audit['issues']}")
                self.assertEqual(
                    audit["readiness"],
                    "Ship Ready",
                    f"{key} was {audit['readiness']}: {audit['issues']}",
                )
                self.assertEqual(audit["stats"]["orphaned_files"], [])
                self.assertEqual(audit["stats"]["broken_links"], [])

        # Lean archetype should score N/A on progressive disclosure (anti-tunnel-vision)
        lean = skill_builder.ARCHETYPES["lean"]
        lean_audit = skill_builder.self_audit_bundle(lean["name"], skill_builder.build_bundle(lean))
        self.assertEqual(lean_audit["rubric"]["progressive_disclosure"], "N/A")

    def test_yaml_description_handles_colons_and_strips_angle_brackets(self):
        spec = {
            "name": "API: Helper <v2>!",
            "summary": "Debugs HTTP errors: 401, 403, and <token> failures",
            "trigger_when": "fixing auth headers or token refresh bugs",
            "trigger_dont": "creating new OAuth providers",
            "steps": [{"title": "Verify token expiry", "detail": "Decode JWT claims and validate `exp`."}],
            "gotchas": [{"title": "Clock skew", "detail": "Allow 60s leeway on `nbf` claims."}],
        }
        norm = skill_builder.normalize_spec(spec)
        self.assertEqual(norm["name"], "api-helper-v2")
        bundle = skill_builder.build_bundle(norm)
        md = bundle["SKILL.md"]
        frontmatter = md.split("---")[1]
        self.assertIn("description: >-", frontmatter)
        self.assertNotIn("<token>", frontmatter)

        audit = skill_builder.self_audit_bundle(norm["name"], bundle)
        self.assertTrue(audit["ok"])
        self.assertEqual(audit["readiness"], "Ship Ready")
        codes = {i["code"] for i in audit["issues"]}
        self.assertNotIn("UNQUOTED_COLON", codes)
        self.assertNotIn("ANGLE_BRACKETS_IN_DESC", codes)

    def test_bundled_files_auto_linked_and_path_traversal_rejected(self):
        with self.assertRaises(ValueError):
            skill_builder.validate_bundled_path("../secrets.md")
        with self.assertRaises(ValueError):
            skill_builder.validate_bundled_path("/etc/passwd")
        with self.assertRaises(ValueError):
            skill_builder.validate_bundled_path("random/foo.md")

        spec = {
            "name": "bundled-demo",
            "summary": "Validates deployment manifests with deterministic scripts.",
            "trigger_when": "Use when checking k8s manifests before applying.",
            "trigger_dont": "Don't use for editing Helm charts.",
            "steps": [{"title": "Validate manifest", "detail": "Run the bundled script and verify exit code 0."}],
            "gotchas": [{"title": "Missing namespace", "detail": "Always pass `--namespace` explicitly."}],
            "bundled_files": [
                {"path": "scripts/check.py", "load_when": "Run `python3 scripts/check.py <file>` before applying."},
                {"path": "scripts/check.sh", "load_when": "Run `bash scripts/check.sh <file>` on minimal containers."},
                {"path": "scripts/check.mjs", "load_when": "Run `node scripts/check.mjs <file>` in Node repos."},
                {"path": "references/errors.md", "load_when": "Read `references/errors.md` when admission webhooks reject a pod."},
            ],
        }
        bundle = skill_builder.build_bundle(spec)
        # Generated Python script must be valid Python syntax
        ast.parse(bundle["scripts/check.py"])

        audit = skill_builder.self_audit_bundle("bundled-demo", bundle)
        self.assertTrue(audit["ok"])
        self.assertEqual(audit["readiness"], "Ship Ready")
        self.assertEqual(audit["rubric"]["progressive_disclosure"], "Strong")
        self.assertEqual(audit["stats"]["orphaned_files"], [])
        self.assertEqual(audit["stats"]["broken_links"], [])

    def test_write_skill_dir_overwrite_protection_and_dry_run(self):
        spec = skill_builder.ARCHETYPES["lean"]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            # Dry run must not write files
            dry = skill_builder.write_skill_dir(spec, root, dry_run=True)
            self.assertTrue(dry["dry_run"])
            self.assertFalse((root / spec["name"] / "SKILL.md").exists())

            # Real write creates directory and SKILL.md
            res = skill_builder.write_skill_dir(spec, root)
            self.assertTrue((root / spec["name"] / "SKILL.md").is_file())
            self.assertEqual(res["audit"]["readiness"], "Ship Ready")

            # Second write without force fails cleanly
            with self.assertRaises(FileExistsError):
                skill_builder.write_skill_dir(spec, root, force=False)

            # With force=True succeeds
            res2 = skill_builder.write_skill_dir(spec, root, force=True)
            self.assertTrue(res2["audit"]["ok"])

    def test_write_skill_zip(self):
        spec = skill_builder.ARCHETYPES["scripted"]
        with tempfile.TemporaryDirectory() as tmp:
            zpath = Path(tmp) / "release-changelog-gate.zip"
            res = skill_builder.write_skill_zip(spec, zpath)
            self.assertTrue(zpath.is_file())
            self.assertEqual(res["audit"]["readiness"], "Ship Ready")
            with zipfile.ZipFile(zpath, "r") as zf:
                names = set(zf.namelist())
                self.assertIn("release-changelog-gate/SKILL.md", names)
                self.assertIn("release-changelog-gate/scripts/verify_changelog.py", names)
                self.assertIn("release-changelog-gate/references/release-policy.md", names)

    def test_self_audit_flags_filler_and_interactive_script(self):
        spec = {
            "name": "bad-draft",
            "summary": "Builds widgets.",
            "trigger_when": "Use when building widgets.",
            "trigger_dont": "Don't use for testing.",
            "purpose": "## What is a widget?\nAlways follow best practices and handle errors appropriately.",
            "steps": [{"title": "Run script", "detail": "Run `scripts/prompt.py`."}],
            "gotchas": [],
            "bundled_files": [
                {
                    "path": "scripts/prompt.py",
                    "load_when": "Run `scripts/prompt.py` during build.",
                    "content": "val = input('Enter value: ')\nprint(val)\n",
                }
            ],
        }
        bundle = skill_builder.build_bundle(spec)
        audit = skill_builder.self_audit_bundle("bad-draft", bundle)
        codes = {i["code"] for i in audit["issues"]}
        self.assertIn("GENERIC_FILLER", codes)
        self.assertIn("INTERACTIVE_SCRIPT", codes)
        self.assertEqual(audit["readiness"], "Needs Refinement")

    def test_cli_spec_roundtrip_and_strict_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            spec_file = Path(tmp) / "spec.json"
            out_dir = Path(tmp) / "skills"
            spec_file.write_text(json.dumps(skill_builder.ARCHETYPES["progressive"]), encoding="utf-8")

            rc = skill_builder.main([
                "--from-spec", str(spec_file),
                "--output-dir", str(out_dir),
                "--strict",
                "--format", "json",
            ])
            self.assertEqual(rc, 0)
            self.assertTrue((out_dir / "webhook-incident-triage" / "SKILL.md").is_file())
            self.assertTrue((out_dir / "webhook-incident-triage" / "references" / "signature-debugging.md").is_file())


if __name__ == "__main__":
    unittest.main()
