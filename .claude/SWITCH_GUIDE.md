# Switch guide: copy-paste messages

**How it works.**
- **Claude:** one Sonnet build session runs M0–M12 in 3 stages (CLAUDE.md §9.3). Inside a stage it runs milestone after milestone with no stops: full tests, Opus audit and mandate check after each.
- **Codex:** one session runs C0–C8 back to back. Its work is audited by Opus automatically through `.claude/WEB_AUDIT.md`.
- **You act only at:**
  - the start;
  - the Codex start (once);
  - Gate 1, Gate 2 and Final;
  - `continue` after a usage-limit reset;
  - Figma approval;
  - anything starting with `BLOCKED` or `SWITCH →`.
- Every message that needs you ends with "Next — paste this": paste exactly that.

Folders: `D:\Yubi project\yubi-challenge` (Claude), `D:\Yubi project\yubi-web` (Codex).

## 0. One-time setup (owner)
```powershell
winget install --id=astral-sh.uv -e
```
```powershell
winget install --id=ezwinports.make -e
```
Reopen the terminal so `uv` and `make` are on PATH. The public repo `manoj291205/yubi-challenge-drishti` already exists.

## 1. Start the Sonnet build session (once, for M0–M12)
New Claude Code session in `D:\Yubi project\yubi-challenge`, model **Sonnet 5.5**:
```
Start the Yubi P2 build. Read CLAUDE.md fully (especially §0, §3, §6, §7 and §9), docs/PSEUDOCODE.md, HANDOFF.md, PROGRESS.md, AGENTS.md and every file in .claude/. GitHub remote: https://manoj291205@github.com/manoj291205/yubi-challenge-drishti.git. Run the §8 session checklist, then run Stage A (M0 → M6) back to back per §6 and §9.3: after each milestone run test-runner (full), the Opus step-auditor (or the CP / quant-reviewer it calls for) and mandate-checker, then commit, push, tag, log it in PROGRESS.md and continue. After M0 is pushed, give me the Codex start message (SWITCH_GUIDE §2) and keep going. At each milestone end, audit new web-c* tags with web-auditor into .claude/WEB_AUDIT.md. Stop only at Gate 1 (after M6) with the §7 gate report, or for a §9.5 stop rule.
```

## 2. Start Codex (once, when the build session says M0 is pushed)
```powershell
cd "D:\Yubi project\yubi-challenge"; git worktree add "..\yubi-web" -b web; git -C "..\yubi-web" push -u origin web
```
Open Codex in `D:\Yubi project\yubi-web` and send:
```
Read AGENTS.md fully, then docs/PSEUDOCODE.md §W and §W2, and CLAUDE.md §2 and §5 for context. You only ever write src/web/** and .codex/**. Keep this one session for C0–C8 and run the milestones back to back per AGENTS.md §5: after each one passes lint/typecheck/test/build, commit, tag web-cN, push origin web, write the §7 entry in .codex/WEB_PROGRESS.md, and start the next. Before every milestone, git fetch --tags (merge main yourself when m2-contract or m8-api appears) and read D:\Yubi project\yubi-challenge\.claude\WEB_AUDIT.md: fix every FAIL item first, with tests. Message me only when you hit an AGENTS.md stop reason or need a SWITCH. Start C0 now.
```

## 2b. Figma design (separate Opus session, already running)
Choose a direction, approve the pages (core by Fri 09:00, the rest by Sat 09:00). When the handoff files are in `docs/design/`, send this to the build session (this is allowed mid-stage):
```
Mockups approved: commit docs/design/ now (stage only that folder), push, then continue where you were.
```
Codex gets them on its next `git merge main`.

## 3. After a usage-limit stop (either session)
Once the limit resets, send in the same session:
```
continue
```

## 4. Only if a session is lost (crash, deleted, or full beyond compaction)
New Claude session, Sonnet 5.5:
```
Resume the Yubi P2 build. Read CLAUDE.md, docs/PSEUDOCODE.md, HANDOFF.md, PROGRESS.md, AGENTS.md and .claude/*.md, run the §8 checklist, then continue the current stage from the first milestone not logged as done in PROGRESS.md, per §9.3. Stop only at the stage's gate or for a §9.5 stop rule.
```
New Codex session: send the §2 message, but replace "Start C0 now." with "Continue from the first milestone not in .codex/WEB_PROGRESS.md."

## 5. Gate 1 (after M6, Fri night)
Read the gate report: per-milestone lines, CP1 result, Codex audit status, cuts taken. Raise anything you disagree with; otherwise send:
```
Gate 1 approved. Run Stage B (M7 → M9) back to back per §9.3, with CP2 after M7. Stop at Gate 2.
```

## 6. Gate 2 (after M9, Sat ~19:00) + merge web (I3)
1. Check the newest entry in `.claude/WEB_AUDIT.md` is PASS. If it is FAIL, wait for Codex to fix and the next audit.
2. Tell Codex:
```
Stop committing until I say resume; I am merging web into main.
```
3. Merge:
```powershell
cd "D:\Yubi project\yubi-challenge"; git fetch origin; git merge --no-ff origin/web -m "merge(web): integrate frontend"; git push origin main
```
4. Build session:
```
Gate 2 approved and web is merged. Run Stage C (M10 → M12) back to back per §9.3, then CP3 at Sun 10:00. Stop at the Final gate.
```
5. Codex:
```
Resume: git merge main, then continue with C7 and C8 back to back. Web freeze is Sun 10:00: no commits after that.
```

## 7. Sun 10:00: web freeze (I4)
Codex:
```
Web freeze now: commit and push anything finished, then stop. No more commits.
```
Build session (only if Codex pushed after the Gate 2 merge):
```
Merge origin/web into main once more (web is frozen), push, then continue CP3.
```

## 8. Final gate (Sun ~11:00, after CP3)
If the CP3 verdict ends `Checkpoint done — safe to continue.`, send:
```
Final gate approved. Tag v1.0-freeze and push. From now on edit only SUBMISSION.md, README.md and docs/.
```
At 13:30, send:
```
Fill the SUBMISSION header (name <…>, Vellore Institute of Technology | <roll>, repo URL), leave the hash field empty, run docs-checker, commit "docs: final submission content", tag submission-content, push and verify. Then write that commit's SHA into the hash field as "<SHA> (the following commit, tagged submission, adds only this line)", commit "docs: submission hash", tag submission, push and verify. Check git diff submission-content submission --stat = 1 line in SUBMISSION.md. Print the submission SHA.
```
By 14:00, send the coordinator exactly:
1. full name and college roll number;
2. "Problem 2 – Illiquid Asset Valuation & Uncertainty Calibration";
3. https://github.com/manoj291205/yubi-challenge-drishti;
4. the `submission` SHA.

## 9. Stops between gates
- **`BLOCKED — needs owner: …`**: answer in plain words in the same session, e.g. `Use option 2.`
- **`BLOCKED — needs Opus: …`**: the build session launches `opus-checkpoint` itself. You act only if it says `SWITCH →`; then follow its exact text.
- **`SWITCH → …`**: paste exactly what it gives you, where it says.
- **Override a cut** (cuts are applied automatically per CLAUDE.md §6.3):
```
Undo the cut of <item> and do it after all; report the time impact.
```
