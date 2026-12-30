# Step 3: Driving Tableau — hover text, Layout pane, scrolling

## LLM prompt

Read `pr_info/steps/summary.md`, then implement this step (`pr_info/steps/step_3.md`) for issue
#257. Steps 1 and 2 are already done. Edit only `.claude/skills/tableau_ui_test/SKILL.md`. Change
sentences, add no section. Keep the writing style of the file. One commit for this step.

## WHERE

`.claude/skills/tableau_ui_test/SKILL.md`, section "Driving Tableau".

## WHAT

Text edits, no functions.

1. **Bullet "Right-click menus and filter boxes need `request_full_control`…":** add hover text
   (tooltips) to what needs it: a background click selects the mark but shows no tooltip.
2. **New bullet, exact zone sizes:** select the zone and read the Layout pane. A dashboard of
   1000 px fits only with the side bar hidden (**Window > Show Side Bar**); then click "Layout" in
   the narrow bar.
3. **New bullet, scrolling:** `app_scroll` had no effect on a dashboard; dragging the scroll bar
   with `app_drag` worked.

Put the two new bullets after the `request_full_control` bullet, before "Unable to complete
action".

## HOW

`read_file` the section, then `edit_file` on the `request_full_control` bullet (one edit for all
three changes is fine, since they are next to each other).

## ALGORITHM

```
read "Driving Tableau"
edit_file(request_full_control bullet -> bullet with hover text + two new bullets)
search_files(SKILL.md, "tooltip|Layout pane|app_drag") -> expect three matches in "Driving Tableau"
```

## DATA

None. The skill text is the result.

## TESTS

- Test files: none (Markdown only).
- Slow or integration tests: none.
- Check: the search in ALGORITHM, and one read-through of the whole file for contradictions
  (section 1 against "Lists", the save dialog, the folder paths in the note example). If `SKILL.md`
  doesn't have the section "Driving Tableau", write one line to `pr_info/.blocked.txt` and stop.
