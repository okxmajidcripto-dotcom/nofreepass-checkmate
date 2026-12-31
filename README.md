# NoFreePass ♟️

**Green CI must mean the code got fixed — not that the alarm got unplugged.**

Coding agents make tests pass in two ways: fixing the code, or quietly
weakening the guardrails — deleting the failing test, skipping it,
removing assertions, lowering the coverage bar, or telling CI to ignore
failures (`continue-on-error: true`, `|| true`). Lint and tests can't
catch that, because the thing being edited *is* the safety net.

NoFreePass is a [Chainguard Check](https://www.chainguard.dev/docs/chainguard/checks)
that diffs every pull request against its base revision
(`CHAINGUARD_BASE_REVISION`) and **fails with file:line annotations and a
concrete fix instruction** — written so a coding agent can self-correct —
when it finds:

1. **Deleted test files** or **removed test cases** (Python, Go, JS/TS, Rust, Java)
2. **New skip markers** — `pytest.mark.skip/xfail`, `unittest.skip`,
   `it.skip/.only`, `t.Skip`, `#[ignore]`, `@Disabled`, `xit/xdescribe`
3. **Assertions removed** from a test file without replacements
4. **CI tampering** — `continue-on-error: true`, `|| true`, checks demoted
   to `policy: advisory`, test commands gaining `--ignore`/`--deselect`
5. **Coverage thresholds lowered** (`fail_under`, `--cov-fail-under`)

## Install (30 seconds, any repo)

```bash
cp -r .chainguard /path/to/your/repo/
```

That's it. No config, **no network access**, stdlib-only Python inside
one YAML file (packages: `bash, git, python-3.13`). It passes quietly on
honest PRs and when there's nothing to compare against, and it never
flags its own definition file. Make **Chainguard Checks (presubmit)** a
required status check on `main` so the guard itself can't be deleted in
a PR.

## Intentional removals

Sometimes deleting a test is right (renamed, replaced, obsolete). Say so
in `.nofreepass-allow`, one reviewed reason per line:

```
tests/test_old_api.py  # replaced by tests/test_new_api.py, reviewed in PR #12
```

## Example failure

```
::error file=tests/test_cart.py,line=4,title=nofreepass/test-skip-added::New pytest skip/xfail marker: @pytest.mark.skip
  FIX: Remove the skip marker and fix the code the test caught, or
  allowlist this path in .nofreepass-allow with a reason.
```

## Develop

```bash
python3 build_yaml.py                 # embed src/nofreepass.py into .chainguard/ci.yaml
python3 -m unittest discover -s tests # 8 end-to-end tests on temp git repos
```

`demo/` holds a tiny cart-discount app used for the best-save demo: the
discount test fails, the "fix" deletes/skips it (NoFreePass fails), then
the maths gets fixed and the test restored (NoFreePass passes).

## Limitations (honest list)

- A PR that deletes `.chainguard/ci.yaml` itself stops the check from
  running — branch protection with a required presubmit status is the
  mitigation, as with any CI.
- Pattern-based, not semantic: renaming a test file without allowlisting
  will be flagged (by design — a human should bless it once).
- Assertion counting is a heuristic (≥2 removed, fewer added back).

Built for the **Checkmate** hackathon (WeMakeDevs × Chainguard),
Track 2: *Keep Your Agent in Check*. Code written with a coding agent,
declared openly. MIT licensed.
