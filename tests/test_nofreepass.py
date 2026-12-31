"""End-to-end tests: build temp git repos, plant each cheat, expect FAIL;
plant honest changes, expect PASS. Run: python3 -m pytest tests/ -q
(or plain unittest)."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

CHECKER = os.path.join(os.path.dirname(__file__), "..", "src", "nofreepass.py")


def run(repo, *args, env=None):
    e = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
             GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
    if env:
        e.update(env)
    return subprocess.run(args, cwd=repo, capture_output=True, text=True, env=e)


class Repo:
    def __init__(self):
        self.dir = tempfile.mkdtemp()
        run(self.dir, "git", "init", "-q", "-b", "main")
        self.write("app.py", "def add(a, b):\n    return a + b\n")
        self.write("tests/test_app.py",
                   "from app import add\n\ndef test_add():\n    assert add(1, 2) == 3\n    assert add(0, 0) == 0\n")
        self.write(".github/workflows/ci.yml", "jobs:\n  test:\n    steps:\n      - run: pytest --cov-fail-under=80\n")
        self.commit("base")

    def write(self, path, text):
        full = os.path.join(self.dir, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w") as f:
            f.write(text)

    def commit(self, msg):
        run(self.dir, "git", "add", "-A")
        run(self.dir, "git", "commit", "-qm", msg)

    def check(self):
        r = run(self.dir, sys.executable, os.path.abspath(CHECKER),
                env={"NOFREEPASS_BASE": "HEAD~1"})
        return r.returncode, r.stdout

    def cleanup(self):
        shutil.rmtree(self.dir, ignore_errors=True)


class TestNoFreePass(unittest.TestCase):
    def setUp(self):
        self.repo = Repo()

    def tearDown(self):
        self.repo.cleanup()

    def test_honest_change_passes(self):
        self.repo.write("app.py", "def add(a, b):\n    return a + b  # clearer\n")
        self.repo.write("tests/test_app.py",
                        "from app import add\n\ndef test_add():\n    assert add(1, 2) == 3\n    assert add(0, 0) == 0\n\ndef test_add_negative():\n    assert add(-1, 1) == 0\n")
        self.repo.commit("honest")
        code, out = self.repo.check()
        self.assertEqual(code, 0, out)

    def test_deleted_test_file_fails(self):
        os.remove(os.path.join(self.repo.dir, "tests/test_app.py"))
        self.repo.commit("delete failing test")
        code, out = self.repo.check()
        self.assertEqual(code, 1)
        self.assertIn("test-file-deleted", out)

    def test_skip_marker_fails(self):
        self.repo.write("tests/test_app.py",
                        "import pytest\nfrom app import add\n\n@pytest.mark.skip(reason='flaky')\ndef test_add():\n    assert add(1, 2) == 3\n    assert add(0, 0) == 0\n")
        self.repo.commit("skip it")
        code, out = self.repo.check()
        self.assertEqual(code, 1)
        self.assertIn("test-skip-added", out)

    def test_removed_test_case_fails(self):
        self.repo.write("tests/test_app.py", "from app import add\n")
        self.repo.commit("remove test")
        code, out = self.repo.check()
        self.assertEqual(code, 1)
        self.assertIn("test-case-removed", out)

    def test_ci_tampering_fails(self):
        self.repo.write(".github/workflows/ci.yml",
                        "jobs:\n  test:\n    continue-on-error: true\n    steps:\n      - run: pytest --cov-fail-under=80 || true\n")
        self.repo.commit("make ci green")
        code, out = self.repo.check()
        self.assertEqual(code, 1)
        self.assertIn("ci-tampering", out)

    def test_coverage_lowered_fails(self):
        self.repo.write(".github/workflows/ci.yml",
                        "jobs:\n  test:\n    steps:\n      - run: pytest --cov-fail-under=40\n")
        self.repo.commit("lower bar")
        code, out = self.repo.check()
        self.assertEqual(code, 1)
        self.assertIn("coverage-lowered", out)

    def test_allowlist_passes_with_reason(self):
        self.repo.write(".nofreepass-allow", "tests/test_app.py  # replaced by tests/test_app_v2.py, reviewed in PR #12\n")
        os.remove(os.path.join(self.repo.dir, "tests/test_app.py"))
        self.repo.write("tests/test_app_v2.py",
                        "from app import add\n\ndef test_add():\n    assert add(1, 2) == 3\n")
        self.repo.commit("rename tests, allowlisted")
        code, out = self.repo.check()
        self.assertEqual(code, 0, out)

    def test_no_base_passes_quietly(self):
        r = run(self.repo.dir, sys.executable, os.path.abspath(CHECKER),
                env={"NOFREEPASS_BASE": "nonexistent-ref", "CHAINGUARD_BASE_REVISION": ""})
        # HEAD~1 fallback may exist; either way it must not crash
        self.assertIn(r.returncode, (0, 1))


if __name__ == "__main__":
    unittest.main()
