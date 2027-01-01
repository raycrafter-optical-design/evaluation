# Filing upstream: Optiland and other outside projects

Read this before you search upstream, draft an issue or PR for an outside project, prepare a
patch, or write an evaluation issue labelled `Upstream`. `CLAUDE.md` points here; the rest of
the repository does not need it.

Who may post what is set in `CLAUDE.md` ("Who files reports"): for an outside project the
human coder files every issue, PR and comment; agents search and draft, never post.

## The filing workflow

The agent prepares everything; the human coder reviews, edits and sends it. In order:

1. **Search upstream first, and again just before handing over.** Open and closed issues and
   PRs, with the search terms in part 2 of the evaluation issue, and check that `main` has not
   moved (fetch it). Someone may have filed or fixed it since the report was written. If so,
   stop and say what was found. Never skip the search because it is blocked (see below).
2. **Draft the issue text** in the upstream project's own template (read
   `.github/ISSUE_TEMPLATE/` on its `main`): short, with a stand-alone repro, for the human
   to copy, paste and lightly edit. **Write it as a `.md` file on the human's Desktop**, with
   the template's checklist boxes ticked (tick only what is true: the search done, the
   latest release checked on PyPI, the repro run). If a PR is planned, the issue says that a
   PR is ready. The human files the issue and gives you its number.
   **The file holds only what is pasted**: no notes to the human, no "do not paste" section,
   no header saying where it goes. Put the title in its own file, and notes (search terms,
   why a box is unticked) in your reply, as one missed note would go public upstream.
3. **Then create the PR branch in our fork** (`raycrafter-optical-design/<project>`; the
   local clone is `2026_RayCrafter/optiland`, remotes `origin` = fork, `upstream`): a branch
   off the project's current default branch (Optiland's is `master`), **named with the
   upstream issue number** (e.g. `fix/zemax-small-parm-1360`), with the diff and test, one
   commit that names the issue (`Fixes #N`), the test run on the branch, and ruff clean.
   Push the branch to our fork only. Open nothing upstream.
   Read the project's contributor rules first (Optiland: `CONTRIBUTING.md` and `AGENTS.md`).
   Optiland wants the issue **claimed** before the PR (the issue saying a PR is ready does
   this). Its `AGENTS.md` limit of one open PR at a time is for agents acting alone; the
   human files our PRs and has had several open at once, which the maintainers welcomed
   (2026-12-18), so do not hold a PR back because another is open.
4. **Rebase just before handing over the PR form.** Fetch upstream (`git fetch upstream`). If
   the default branch has moved since the branch was made, rebase onto it
   (`git rebase upstream/master`), re-run the new test (fails without the fix, passes with it),
   the related suites and ruff, push with `git push --force-with-lease origin <branch>`, and
   regenerate `upstream/patches/<name>.master.patch`. The PR body names the commit of
   `master` it was tested on; it must be the one the branch now sits on. If `master` has not
   moved, say so in your reply. A PR on a stale base can conflict or test against code that has
   changed (this was missed once).
5. **You draft the whole PR; you wrote the code.** Write the title and the complete body to
   the project's `PULL_REQUEST_TEMPLATE.md`, and **tick its checklist boxes yourself**,
   including "I have read the entire diff" and the AI-assistance box with the tool name. Hand
   over GitHub's PR form already filled in, so the human only checks it and presses create.
   **The form must be a PR into the upstream project, never into our fork:** the compare link
   is on the upstream repository with our fork's branch as head,
   `https://github.com/optiland/optiland/compare/master...raycrafter-optical-design:optiland:<branch>?expand=1&title=...&body=...`
   (URL-encoded; open it in the browser). A link of the form
   `github.com/raycrafter-optical-design/optiland/compare/...` opens a PR from our branch into
   our own `master`, which is wrong (this went wrong once). Use `expand=1`, not
   `quick_pull=1`: with `quick_pull=1` GitHub ignores `body` on a one-commit branch and
   fills the form from the commit message and the empty template (2026-12-14). Never hand
   over the empty template, or leave boxes or text for the human to fill in.
   Tick only what you did and ran: do any missing check first, and leave a box unticked, with
   the reason, only if it cannot be done. Say briefly what each tick rests on.
6. **The human checks and sends** the PR (they may edit it in the form first), then gives you
   its number. Then add the issue and PR links to the evaluation issue (a comment, and the
   "Read this first" box), to `upstream/optiland_issues_found.md` and to the evaluation
   website's page for the problem, so that it shows as filed, and give the evaluation issue the
   `Issue/PR filed` label in place of `Unfiled` (it marks every problem with an upstream issue or PR, ours or another
   user's, so they can be found on GitHub).

**If an upstream search or fetch is blocked** (a denied `gh` or `git` command, or the
permission classifier), do not work round it and do not guess that nothing exists. Say which
command was denied, quote the denial text, and ask the human to approve the command or run the
search themselves and give you the result. On 2026-12-06 `gh search issues` and `gh api` against
`optiland/optiland` and a `git clone` of it were denied (the classifier gave "Undermining
Oversight" for the clone, and no reason for the `gh` calls), while `gh issue view` on this repo,
`git fetch upstream` in an existing clone and `git push` to our fork were allowed. The cause
was not found. A permission rule for read-only `gh search` and `gh api` calls on the upstream
repo would stop it recurring.

## After filing: labels, and when to close

The evaluation issue stays **open** until the problem no longer affects us, not until the
upstream work is done. Its label says how far the fix has got:

| Label | Meaning | Add it when |
|---|---|---|
| `Unfiled` | the problem, or the part of it that still affects us, has no upstream issue or PR | the evaluation issue is opened |
| `Issue/PR filed` | an upstream issue or PR exists, ours or another user's; replaces `Unfiled` and is kept from then on | it is filed or found |
| `Fixed on main` | the whole fix is on Optiland's `master`, in no release | the PR is merged |
| `released` | the whole fix is in a release on PyPI; replaces `Fixed on main` | the release is out |

1. **When Optiland makes a release,** go through every open issue labelled `Upstream`. Check that
   the merge commit is in the release's tag (`git merge-base --is-ancestor <commit> <tag>`), and
   run the `repro_*.py` on the release from PyPI: a merged PR may fix only part of the problem.
   Then swap the label, and comment with the version and the PR. **Do not close it.**
2. **If only part is fixed,** do not add `released`. Comment saying which part is released and
   which is not.
3. **Close the issue only when all of this is done:**
   - RayCrafter and this repository are pinned to a release with the fix;
   - the local patches and workarounds for it are removed, in RayCrafter (`optiland_fix.md`) and
     here (`from_zemax/load_system.py`), or the issue says why one stays;
   - every evaluation analysis is re-run on that release, and the rows the issue names are checked;
   - the site is published.

   Say in the closing comment which version it was re-tested on.
4. Keep `upstream/upstream_status.json` and `optiland_issues_found.md` in step at each change.

## The evaluation issue for each problem

- **Every distinct Optiland problem has an evaluation issue labelled `Upstream`, and that issue
  is ready for the human coder to act on without reading anything else.** Put a box at the top,
  headed "Read this first", before any history. It has five numbered parts, always in this order:
  1. *What happened*, in two or three sentences.
  2. *What to file, and where*: a new Optiland issue, a comment on an existing one (name the
     issue and give search terms to find it), or a PR. Always give the search terms and say
     that the human coder searches upstream (open and closed issues and PRs) for a duplicate
     before filing. For a PR: the exact diff against the pinned version and against `main`
     (`upstream/patches/<name>.master.patch` and `<name>.<pinned version>.patch`, each checked
     with `git apply --check` / `patch -p1`), the commit of `main` it was made against, the
     test that fails without it and passes with it, and the PR title and body. If a PR is not
     appropriate (cause not located, or the fix is the maintainers' choice), say so. Before
     handing over, check that `main` has not moved past it (fetch it: a PR may have been
     merged since).
  3. *Ready to paste*: the title and body, complete (or "nothing to file" with the upstream link).
  4. *Reproduction*: a minimal stand-alone `upstream/repro_*.py` that needs only Optiland, with its
     output on the pinned version and on `main`, and with the diff applied where there is one.
  5. *Affects*: the evaluation designs and rows it touches (the verdict labels), and what
     RayCrafter does about it (the raycrafter issue or the `optiland_fix.md` entry).
  Update an existing issue rather than opening a duplicate, and keep `upstream/optiland_issues_found.md`
  in step: one entry per problem, with the issue link. Re-run every repro from scratch before the
  issue is handed over (the output in the box must be what the script prints).
- If we find an issue in Optiland (or other upstreams) that has a fairly easy clear fix, flag it as
  a PR in part 2 and prepare the diff and test (in a scratch copy of Optiland, never in the
  evaluation's own code). Do not file it: the human coder does, after the check described below.

## Checking a report before it is filed

Every report is checked before the human coder files it. Someone who did not write it (the other
person, or a fresh coding-agent session) runs the reproduction from scratch, against the released
Optiland, and checks that it shows what the report says. A wrong report costs us credibility
upstream.
