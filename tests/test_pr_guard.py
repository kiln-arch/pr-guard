#!/usr/bin/env python3
import importlib.machinery
import importlib.util
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
loader = importlib.machinery.SourceFileLoader("pr_guard", str(ROOT / "pr-guard"))
spec = importlib.util.spec_from_loader("pr_guard", loader)
pg = importlib.util.module_from_spec(spec)
sys.modules["pr_guard"] = pg
loader.exec_module(pg)

FIXTURE = (ROOT / "fixtures" / "risky-pr.diff").read_text()


class TestPrGuard(unittest.TestCase):
    def test_fixture_triggers_all_six_checks(self):
        rep = pg.scan(FIXTURE)
        failed = {c["rule"] for c in rep["checks"] if c["status"] == "FAIL"}
        self.assertEqual(failed, {r for r, _ in pg.CHECKS})
        self.assertGreaterEqual(rep["summary"]["critical"], 4)

    def test_secrets_are_redacted(self):
        rep = pg.scan(FIXTURE)
        blob = json.dumps(rep)
        self.assertNotIn("sk_demo_51Nx8Q2eZvKYlo2C9mQ7pLk3JhGfDsA1wQ", blob)
        self.assertNotIn("AKIAIOSFODNN7EXAMPLE", blob)
        self.assertIn("[REDACTED]", blob)

    def test_safe_diff_passes(self):
        safe = """diff --git a/src/app.py b/src/app.py
--- a/src/app.py
+++ b/src/app.py
@@ -1,2 +1,4 @@
 def hello():
-    return 1
+    api_key = os.environ["API_KEY"]
+    return 2
diff --git a/tests/test_app.py b/tests/test_app.py
--- /dev/null
+++ b/tests/test_app.py
@@ -0,0 +1,2 @@
+def test_hello():
+    assert hello() == 2
"""
        rep = pg.scan(safe)
        self.assertEqual(rep["summary"]["total"], 0)
        self.assertTrue(all(c["status"] == "PASS" for c in rep["checks"]))

    def test_hunk_line_numbers(self):
        files = pg.parse_diff(FIXTURE)
        env = next(f for f in files if f.path == ".env.production")
        self.assertEqual(env.added[0].lineno, 1)
        sess = next(f for f in files if f.path == "src/auth/session.py")
        api_key_line = next(a.lineno for a in sess.added if "API_KEY" in a.text)
        self.assertEqual(api_key_line, 12)

    def test_missing_tests_only_on_large_source_change(self):
        small = """diff --git a/src/a.py b/src/a.py
--- a/src/a.py
+++ b/src/a.py
@@ -1,1 +1,2 @@
 x = 1
+y = 2
"""
        self.assertEqual(pg.check_missing_tests(pg.parse_diff(small)), [])

    def test_markdown_contains_checklist(self):
        md = pg.to_markdown(pg.scan(FIXTURE))
        self.assertIn("| FAIL | `SECRET_LEAK` |", md)
        self.assertIn("### Findings", md)


if __name__ == "__main__":
    unittest.main()
