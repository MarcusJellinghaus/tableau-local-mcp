# Summary: #242 `/tableau_ui_test next`, a worker for Tableau checks that can be restarted at any time

## Goal

One Claude session works through a list of checks on GitHub. It can be stopped and restarted at any time and loses at most one check. Other sessions only add checks and read the results.

**Documents only, no Python change.** The worker is the existing skill `tableau_ui_test` with a new mode. There is no new agent, skill, tool or script.

## Design changes

| Area | Before | After |
|---|---|---|
| Modes of the skill | single check, test run, second round | plus **list**: `/tableau_ui_test <issue>` for an issue that is a list, and `/tableau_ui_test next` |
| State of a list | only the issue text and the user's message | GitHub (ticked boxes, `Check N:` comments) plus one local note `.scratch/logs/tableau_ui_test/checks.md` |
| Preparation | asks once, then proves that it works | one preparation for all modes. It tests the way in (screen control on, the lock not held, Tableau closed, `demo.twbx`, a picture, quit) and says in one sentence what is missing. In list mode, "ask once" is a one-sentence announcement |
| Looking | subagents in test runs | no subagents in any mode. At most four looks per session in lists and test runs, then `/clear` |
| Taking stock | after 20 cases, in one session | after 20 cases counted across sessions: a counter in the tracker header |
| Permissions | Bash for `tools/tableau_app.py` | plus the full names of `github_issue_comment` and `github_issue_edit` |
| How to add a check | the text of #241 | `docs/quality-loop.md`. `tests/LLM_TEST_PLAN.md` links to it |

### The core rule: one decision table per check

`next`, restart, "Nothing left to do" and each check all use the same table, so restart needs no logic of its own. A check is "still to do" when its box is unticked and the first row doesn't apply.

| Newest trusted `Check N:` comment since `repeat asked` | Starts in the note since the last `repeat asked` for this check | Action |
|---|---|---|
| `not testable: …` | – | skip; named at the end |
| any other result | – | tick only (doesn't count towards the four) |
| none | 2 or more | post `Check N: not testable: got stuck` with the last step that worked, skip |
| none | 0 or 1 | do the check |

- Starts are counted since the last `repeat asked` line for this check (from the top of the note if there is none). A start counts unless a `stopped: <why>` line for the same check follows it.
- A start counts only after the way in was tested.

### The local note

**Maintainer decision, 2026-12-30, replaces every rule on note times in this plan:** the note lines carry no time, because the session has no clock. Only `repeat asked` holds a time: that of the newest `Check N:` comment, copied from GitHub. A comment counts as the result of the repeat only if it is later.

One file, `.scratch/logs/tableau_ui_test/checks.md`. One appended line per event. Each line holds the time, the issue number, the check number and the commit. The time is UTC, ISO 8601 with a `Z` suffix, so it can be compared with the UTC timestamps of GitHub comments:

```
2026-12-30T10:02Z #241 check 10 start f168fd4
2026-12-30T10:03Z #241 check 10 file made f168fd4 .scratch/tableau_ui_test/241-10/demo.twbx
2026-12-30T10:06Z #241 check 10 looked f168fd4
2026-12-30T10:07Z #241 check 10 posted f168fd4
2026-12-30T10:08Z #241 check 10 ticked f168fd4
```

The other lines are `repeat asked` and `stopped: <why>`. `save_file` writes the first line, only when `checks.md` doesn't exist yet; it is never used on an existing note. All later lines, also in later sessions, are added with `append_file`, so the start history is kept. Every line ends with a line break.

### Decisions taken in the discussion

- **Repeat:** the user asks, the note gets `repeat asked`, and the check runs right away. The box is not unticked. If the session stops during a repeat, the user asks again.
- **Stuck:** two counted starts without a result → the third attempt posts `got stuck` instead of starting.
- **Where the rules go:** one new section "Lists" in `SKILL.md`, not a separate file.
- **No duplicate text:** the skill says how the worker does checks, `docs/quality-loop.md` how to add one, and `tests/LLM_TEST_PLAN.md` gives one sentence and a link.

## Files

| File | Change | Step |
|---|---|---|
| `.claude/skills/tableau_ui_test/SKILL.md` | changes that hold for all modes: preparation, no subagents, four looks, `/clear`, 20-case counter, full screen, pictures, log | 1 |
| `.claude/skills/tableau_ui_test/SKILL.md` | list mode: header, mode table, reserved words, new section "Lists" | 2 |
| `docs/quality-loop.md` | new section "Add a check"; rows for lists and the local note | 3 |
| `tests/LLM_TEST_PLAN.md` | one sentence and a link in part 2, "Steps" | 3 |

No folder, module or file is created. Nothing in `src/`, `tools/` or `tests/*.py` changes.

## Notes for the pull request

- The skill has no `disable-model-invocation`, so that an `/epic_run` session can still start it.
- The maintainer steps of the issue ("Before the merge", "After merge") are listed in the PR text. They are not part of the code.
