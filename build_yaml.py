#!/usr/bin/env python3
"""Embed src/nofreepass.py into .chainguard/ci.yaml so the whole Check is
one copyable folder (a stray .py in .chainguard/ would invalidate the
single-file layout, so the script travels inside the YAML)."""
import pathlib

root = pathlib.Path(__file__).parent
src = (root / "src" / "nofreepass.py").read_text()
# Same indent as the script body (6 spaces) so YAML dedent leaves the
# heredoc content flush-left and Python sees its real indentation.
indented = "\n".join("      " + line if line.strip() else "" for line in src.splitlines())
yaml = f"""# NoFreePass - copy this .chainguard folder into any repo. No network,
# no config. It fails PRs that weaken guardrails instead of fixing code:
# deleted/skipped tests, removed assertions, lowered coverage bars, and
# CI tampering (continue-on-error, || true, advisory demotion).
# Intentional removals: allowlist in .nofreepass-allow with a reason.
version: 1
environment:
  packages: [bash, git, python-3.13]
checks:
  nofreepass:
    description: Fails when a PR deletes/skips tests, removes assertions, lowers coverage thresholds, or tampers with CI instead of fixing the code.
    timeout: 5m
    shell: bash
    script: |
      cat > /tmp/nofreepass.py <<'PYEOF'
{indented}
      PYEOF
      python3 /tmp/nofreepass.py
"""
(root / ".chainguard" / "ci.yaml").write_text(yaml)
print("wrote .chainguard/ci.yaml", len(yaml), "bytes")
