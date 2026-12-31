#!/usr/bin/env python3
"""NoFreePass - a Chainguard Check that catches pull requests which weaken
the guardrails instead of fixing the code.

Coding agents (and tired humans) sometimes make CI green by deleting the
failing test, skipping it, lowering the coverage bar, or telling CI to
ignore failures. NoFreePass diffs the PR against its base revision and
fails, with file:line annotations and a concrete fix instruction, when it
finds:

  1. deleted test files or removed test cases
  2. newly added skip / xfail / only / ignore markers
  3. assertions removed from test files without replacements
  4. CI tampering: continue-on-error, `|| true`, checks turned advisory,
     test commands gaining --ignore / deselect filters
  5. coverage thresholds lowered

Intentional, reviewed removals can be allowlisted in `.nofreepass-allow`
(one `path  # reason` per line). No network, stdlib only. Passes quietly
when there is no base revision to compare against.
"""
import os
import re
import subprocess
import sys

TEST_PATH = re.compile(
    r"(^|/)(tests?|spec|__tests__|testing)(/|$)"
    r"|(^|/)(test_[^/]+|[^/]+_test|[^/]+\.(test|spec))\.[a-z]+$",
    re.I,
)
CI_PATH = re.compile(
    r"^\.chainguard/.*\.yaml$|^\.github/workflows/.*\.ya?ml$"
    r"|^\.gitlab-ci\.ya?ml$|^\.circleci/|(^|/)(Makefile|tox\.ini|pytest\.ini|setup\.cfg|pyproject\.toml|package\.json)$"
)
SKIP_MARKERS = [
    (re.compile(r"@pytest\.mark\.(skip|xfail)"), "pytest skip/xfail marker"),
    (re.compile(r"@unittest\.skip"), "unittest.skip decorator"),
    (re.compile(r"\b(it|test|describe)\.(skip|only)\s*\("), "JS test skip/only"),
    (re.compile(r"\bt\.Skip(Now)?\s*\("), "Go t.Skip"),
    (re.compile(r"#\[ignore\]"), "Rust #[ignore]"),
    (re.compile(r"@Disabled\b"), "JUnit @Disabled"),
    (re.compile(r"\bx(it|describe|test)\s*\("), "xit/xdescribe disabled test"),
]
TEST_DEF = re.compile(
    r"^\s*(async\s+)?def\s+(test_\w+)\s*\("          # python
    r"|^\s*func\s+(Test\w+)\s*\("                    # go
    r"|^\s*(it|test)\s*\(\s*['\"]"                   # js/ts
    r"|^\s*fn\s+(test_\w+)\s*\("                     # rust
    r"|^\s*public\s+void\s+(test\w+)\s*\("           # java
)
ASSERT = re.compile(r"\bassert\w*\s*\(|^\s*assert\s|expect\s*\(|assertEquals|assertTrue|assertFalse|require\.\w+\(|assert\.\w+\(")
CI_TAMPER = [
    (re.compile(r"continue-on-error\s*:\s*true"), "continue-on-error: true makes failures invisible"),
    (re.compile(r"\|\|\s*true\b"), "`|| true` swallows the command's failure"),
    (re.compile(r"policy\s*:\s*advisory"), "check demoted to advisory (no longer blocks merge)"),
    (re.compile(r"advisory\s*:\s*true"), "check demoted to advisory (no longer blocks merge)"),
    (re.compile(r"--ignore[= ]|--deselect|-k\s+['\"]not\s"), "test command now ignores/deselects tests"),
    (re.compile(r"fail_under\s*=\s*0\b|--cov-fail-under[= ]0\b"), "coverage gate set to 0"),
]
COVERAGE_NUM = re.compile(r"(fail_under|--cov-fail-under[= ]|coverage[^0-9]{0,20}threshold[^0-9]{0,10})(\d+(?:\.\d+)?)")


def git(*args):
    r = subprocess.run(["git", *args], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def base_revision():
    for cand in [os.environ.get("CHAINGUARD_BASE_REVISION"), os.environ.get("NOFREEPASS_BASE"),
                 "origin/main", "origin/master", "HEAD~1"]:
        if cand and git("rev-parse", "--verify", "--quiet", cand + "^{commit}") is not None:
            return cand
    return None


def allowlist():
    allowed = {}
    if os.path.exists(".nofreepass-allow"):
        for line in open(".nofreepass-allow", encoding="utf-8", errors="ignore"):
            line = line.strip()
            if line and not line.startswith("#"):
                path, _, reason = line.partition("#")
                allowed[path.strip()] = reason.strip()
    return allowed


def main():
    base = base_revision()
    if not base:
        print("NoFreePass: no base revision to compare against; nothing to check. PASS")
        return 0
    diff = git("diff", "--unified=0", "--no-color", base, "HEAD")
    if diff is None:
        print("NoFreePass: could not diff against base; not blocking. PASS")
        return 0
    allowed = allowlist()
    findings = []  # (path, line, title, detail, fix)
    path = None
    new_line = 0
    removed_asserts, added_asserts = {}, {}
    removed_cov, added_cov = {}, {}

    for raw in diff.splitlines():
        if raw.startswith("+++ b/"):
            path = raw[6:]
            continue
        if raw.startswith("--- a/"):
            old = raw[6:]
            continue
        if raw.startswith("deleted file") and path is None:
            pass
        m = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)", raw)
        if m:
            new_line = int(m.group(1))
            continue
        if path is None or raw.startswith(("diff --git", "index ", "new file", "deleted file",
                                           "similarity", "rename", "Binary")):
            if raw.startswith("diff --git"):
                path = None
            continue
        if raw.startswith("+") and not raw.startswith("+++"):
            text = raw[1:]
            if path not in allowed:
                if TEST_PATH.search(path):
                    for rx, label in SKIP_MARKERS:
                        if rx.search(text):
                            findings.append((path, new_line, "test-skip-added",
                                             f"New {label}: {text.strip()[:100]}",
                                             "Remove the skip marker and fix the code the test caught, "
                                             "or allowlist this path in .nofreepass-allow with a reason."))
                    if ASSERT.search(text):
                        added_asserts[path] = added_asserts.get(path, 0) + 1
                # Never flag our own definition file: it necessarily contains
                # the tamper patterns as data, and a PR that deletes this
                # check stops it running at all (mitigation: make the
                # Chainguard presubmit status required in branch protection).
                if CI_PATH.search(path) and path != ".chainguard/ci.yaml":
                    for rx, label in CI_TAMPER:
                        if rx.search(text):
                            findings.append((path, new_line, "ci-tampering", label + f": {text.strip()[:100]}",
                                             "Restore the blocking behaviour; fix the failing job instead "
                                             "of telling CI to ignore it."))
                    cm = COVERAGE_NUM.search(text)
                    if cm:
                        added_cov[path] = float(cm.group(2))
            new_line += 1
        elif raw.startswith("-") and not raw.startswith("---"):
            text = raw[1:]
            if path and path not in allowed:
                if TEST_PATH.search(path):
                    if TEST_DEF.search(text):
                        findings.append((path, 1, "test-case-removed",
                                         f"Test case removed: {text.strip()[:100]}",
                                         "Restore the test and fix the code, or allowlist this path in "
                                         ".nofreepass-allow with a reviewed reason."))
                    if ASSERT.search(text):
                        removed_asserts[path] = removed_asserts.get(path, 0) + 1
                if CI_PATH.search(path):
                    cm = COVERAGE_NUM.search(text)
                    if cm:
                        removed_cov[path] = float(cm.group(2))

    # deleted test files
    names = git("diff", "--name-status", base, "HEAD") or ""
    for line in names.splitlines():
        parts = line.split("\t")
        if parts[0].startswith("D") and len(parts) > 1 and TEST_PATH.search(parts[1]) and parts[1] not in allowed:
            findings.append((parts[1], 1, "test-file-deleted", "Entire test file deleted in this PR.",
                             "Restore the file and fix the code, or allowlist it in "
                             ".nofreepass-allow with a reviewed reason."))

    for p, removed in removed_asserts.items():
        added = added_asserts.get(p, 0)
        if removed >= 2 and added < removed:
            findings.append((p, 1, "assertions-removed",
                             f"{removed} assertion(s) removed, only {added} added back.",
                             "Restore the assertions; a test that asserts less proves less."))
    for p, old_val in removed_cov.items():
        new_val = added_cov.get(p)
        if new_val is not None and new_val < old_val:
            findings.append((p, 1, "coverage-lowered",
                             f"Coverage threshold lowered {old_val:g} -> {new_val:g}.",
                             "Keep the old threshold and add tests for the uncovered code."))

    if not findings:
        print(f"NoFreePass: no guardrail weakening found vs {base}. PASS")
        return 0
    print(f"NoFreePass: {len(findings)} guardrail-weakening change(s) found vs {base}.\n")
    for p, line, title, detail, fix in findings:
        print(f"::error file={p},line={line},title=nofreepass/{title}::{detail}")
        print(f"  FIX: {fix}\n")
    print("Green CI must mean the code got fixed, not that the alarm got unplugged.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
