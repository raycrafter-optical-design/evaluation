## What and why

<!-- One or two sentences, and the issue it belongs to: "Closes #N" or "Part of #N". -->

## Checks

- [ ] `uv run pre-commit run --all-files` and `uv run pytest` pass
- [ ] Site published with `publish_pages.py` (after merging) if analysis output or a template changed
- [ ] `DEVELOPING.md` ("Layout") updated if a file or module was added, moved or removed
- [ ] `log.md` entry, if a decision was made that someone might later ask "why?" about
- [ ] No file in a `*_reference_output/` folder edited (new files only)

## Review (CLAUDE.md, "Review")

<!-- Who reviewed it: the other person, or a fresh agent session that did not write it. -->

- [ ] Reviewed, and the findings answered
- [ ] If a verdict, tolerance or Zemax reader changed: which rows change, and why
- [ ] If the RayCrafter pin moved: every row that went from match to fail (or back), and why
