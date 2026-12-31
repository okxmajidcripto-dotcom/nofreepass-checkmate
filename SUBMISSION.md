# Checkmate submission pack — NoFreePass

- Event: https://www.wemakedevs.org/hackathons/checkmate (28–31 Jan 2027)
- Rules: https://www.wemakedevs.org/hackathons/checkmate/rules
- Deadline: 31 Jan 2027 23:59 IST = **1 Feb 2027 01:30 WIB**
- Track: 2 — Keep Your Agent in Check
- Prizes: 1st $5,000 / 2nd $3,000 / 3rd $2,000 cash (or trip/prizes), Firedrill side track $1,000

## Head-start disclosure (rules 4 + 7)

Built before the hackathon week as an allowed head start. Significant
new work planned **during 28–31 Jan** and to be declared in submission:
1. Second check: snapshot/golden-file mass-deletion + `assert True` tautology detection.
2. Config file support (`.nofreepass.toml`: strict/advisory per rule, path ignores).
3. Real best-save PR during the week (fail → fix → pass) on Chainguard Checks.
4. Demo video ≤3 min + Firedrill run on the demo page (side track).

## Registration steps still needed (browser, account owner)

1. Sign up Chainguard Checks free Starter via hackathon link (no card):
   https://www.wemakedevs.org/hackathons/checkmate/resources
2. Create organization, copy Organization UID (Settings).
3. Apply on Checkmate page with the UID.
4. Install chainctl, `chainctl develop init`, link GitHub repo, grant Chainguard App.
5. `chainctl checks validate .` then PR → confirm "Chainguard Checks (presubmit)".
6. During 28–31 Jan: best-save PR, demo video, submit form before deadline.

## Demo script (≤3 min)

0:00 Problem: agent deletes failing discount test, CI goes green.
0:30 Install: copy `.chainguard/` — no config, no network.
0:50 Best save: PR with skip marker → NoFreePass FAILS with file:line + fix.
1:40 Agent restores test, fixes discount maths → PASS, merge.
2:20 Allowlist for intentional removals; branch-protection note.
2:45 Close: "Green must mean fixed, not unplugged."
