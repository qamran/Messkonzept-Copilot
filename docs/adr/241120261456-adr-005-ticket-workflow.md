# Architecture Decision Record (ADR) 005: Ticket workflow on GitHub Issues and a public Projects board

- **Status:** accepted
- **Date:** 24.11.2026
- **Design reference:** design doc section 14

## Context

The user wants tickets defined in a public place:

- an agent pulls a ticket, breaks it into issues and sub-issues, and works it in atomic commits (under 200 lines where possible), each referencing its issue
- the agent pushes to a separate branch and moves the ticket to *Testing*
- a Fable reviewer agent reviews, merges and closes the ticket

The project has two remotes:

- `origin`: the personal public repo, which is home
- `turing`: the Turing College submission mirror

Issue numbers in the two repos would diverge if both held issues.

## Options considered

| Option | Pros | Cons |
|---|---|---|
| **GitHub Issues (with sub-issues) + a public GitHub Projects board** | Public on the user's profile; issues, branches, commits and PRs link natively; free; scriptable with `gh` | Issues are per repo; the Turing repo needs a mirror |
| Linear | Polished; GitHub integration | Not publicly browsable; no showcase value; one more system |
| Jira | Familiar in industry | Heavy for a solo project; public access needs setup; weaker GitHub link |

**Turing repo issues:**

- (a) auto-copy by a GitHub Action
- (b) the agent creates issues in both repos by hand
- (c) code only, with a link to the home issues

**Trigger:**

- an in-session command
- a loop or schedule
- a GitHub Action running Claude on a label

## Decision

- **Tickets:** GitHub Issues in `qamran/Messkonzept-Copilot` with native **sub-issues**, on a **public GitHub Projects board**. Status field: `Backlog → Ready → In progress → Testing → Done`.
- **Stable keys:** every ticket gets a key `MKC-<n>`, used in the issue title, the branch name (`mkc-<n>-<slug>`) and every commit message.
  - Commit format: `MKC-<n>: <summary>` with a trailer `Refs: qamran/Messkonzept-Copilot#<issue>`.
  - This stays unambiguous across both repos.
- **Turing mirror: option (c), code only.** The Turing repo receives the same commits as the home repo (`main` is pushed to both remotes) but no issues. The README in the repo root links to the public board, the issue list, the design doc and the ADRs (and HANDOFF.md until MKC-585, decision 282, moved it out of git), so reviewers of either repo find the tickets. *(Changed 24.11.2026 by user decision in MKC-2; first decision was option (a), an issue-mirror Action.)*
- **Trigger:** in-session to start ("next ticket"). A loop or schedule may come later. Once started, the development agent goes on to the next ticket or step without asking the user for permission; it stops only for a genuine decision (scope or design choices, user-only setup tasks). *(Added 24.11.2026 at the user's request.)*
- **Agent instructions:** `AGENTS.md` (repo root) holds these rules for both agents, including the review agent's checklist; `CLAUDE.md` is one line importing it (MKC-3).
- **Roles:**
  - **Development agent (Claude Opus 5.5):** pulls a ticket, breaks it into issues and sub-issues, works it in atomic commits (under 200 lines where possible) that each reference their issue, pushes to a separate branch, and moves the ticket to `Testing`.
  - **Review agent (Fable):** reviews the PR, merges it, and closes the ticket. It never writes the code it reviews.
- **Flow per ticket:**
  1. The **development agent** takes the highest-priority `Ready` ticket, sets it to `In progress` and **assigns it to the user (`qamran`)**. The same applies to every sub-issue it creates and to the PR. *(Added 24.11.2026 at the user's request.)*
  2. It breaks the ticket into issues and sub-issues, each with a goal, a test and **success criteria**: a checklist of exactly what must be delivered and true before it counts as done (the ticket format in `docs/superpowers/plans/241120261500-ticket-backlog.md`).
  3. It branches `mkc-<n>-<slug>` from `main`, works test-first, and makes atomic commits (under 200 lines where possible), each referencing its sub-issue.
  4. It pushes the branch, opens a PR (body: `Closes #<issue>` and the key), and sets the ticket to `Testing`.
  5. The **review agent** (Fable) reviews the PR item by item against the ticket's success criteria and the repo standards, and posts its verdict as a PR comment.
  6. **Pass + green CI:** the review agent merges (squash is not used, so the atomic commits are kept), the ticket closes, its status goes to `Done`, and `main` is pushed to both remotes.
  7. **Fail:** the ticket goes back to `In progress`, with the findings listed, and the development agent picks it up again.
- **HANDOFF.md** (repo root) is the restart file for agents: what is done, in progress, next, blocked, and a newest-first log. It is updated in every commit and after every important ticket change (status change, sub-issue created or closed, PR opened or merged, review verdict); changes made outside a branch are recorded in the next commit. `scripts/check_handoff.py` checks its sections. When a session's context passes about 80 %, the development agent tells the user and recommends a restart, after making sure HANDOFF.md is current. *(Added 24.11.2026 at the user's request.)* *(From 27.11.2026, decision 61: `HANDOFF.md` is the coordinator's file; each parallel lane writes only `handoff/lane-<x>.md`, checked by the same script.)*
- **Parallel lanes** *(amended 27.11.2026 in MKC-168, decision 61):*
  - Tickets run in parallel lanes (A extraction, A2 SachsenNetze, B advisor, C decision layer, D RAG), each owning its own package. A ticket that can be built in a lane is built now, whatever its phase (the user's choice). PRs merge as soon as they are ready, not in ticket-number order; the backlog's dependencies still hold.
  - Roles: the **coordinator** (the main session) sets up the lanes and worktrees, owns the shared files and `HANDOFF.md`, runs the merge queue, pushes `turing` and approves the deploy gates; a **test agent** per lane writes red acceptance tests before the development agent starts and runs a mutation pass on the finished branch before its first push (decision 162); a **development agent** per lane builds the ticket; a **review agent** per PR starts only when `gh pr checks` is green.
  - Restart files: each lane writes only `handoff/lane-<x>.md`; `scripts/check_handoff.py` checks them like `HANDOFF.md`.
  - Before a PR, `scripts/pre_pr.sh` runs CI's exact `backend` and `docs` commands and checks the commits; a PR opens only when it exits 0.
  - Merge queue: one merge at a time, by readiness. After each merge, the other open PRs are updated from `main`; a second migration head is re-chained there (`test_single_migration_head` fails until it is).
  - Rules per shared file: AGENTS.md "Parallel lanes".
  - *Amended 30.11.2026 in MKC-246 (the user's choice, to speed up development):*
    - **Pipelining:** while a lane's ticket is in its mutation pass or review, the next ticket's test agent writes red tests in a second worktree, on a branch cut from the open ticket's branch. Its development agent starts only after its dependencies are merged.
    - **Commit-msg hook:** `scripts/commit_msg_hook.py` refuses a subject or `Refs:` line the pre-PR gate would refuse, so the commit is never created.
  - *Amended 02.12.2026 in MKC-309 (decision 114; four review FAILs on stale docs):*
    - **Stale-docs gate:** `scripts/pre_pr.sh` ends with `scripts/pr_docs_report.py`: the PR body names the head and every commit and carries the gate's pytest counts for the head; the restart file was updated after the last code change and names the ticket (and, checked with `--pr N`, the PR); the status doc names the ticket.
    - **Two passes (the user's rule):** the development agent does a docs-fresh pass before every push; the coordinator runs a docs-drift pass before every review, and the review starts only when it finds nothing.
  - *Amended 02.12.2026 in MKC-334 (decision 131; the PR #332 review notes):*
    - **No silent pass:** with `--pr N`, a PR body `gh` can't read fails the report. The ticket key and `PR #<n>` match as whole words (`MKC-30.1` names `MKC-30`, `MKC-309` does not). A `**Last updated:**` line older than the last branch commit that changed its file (less 10 minutes) fails, on docs-only branches too.
    - **Naming the PR:** after the PR opens, the restart file gets a commit naming `PR #<n>`, the gate runs again, and the body is updated and checked with `--pr <n>` (AGENTS.md ticket-flow step 4).
    - **The hook:** the installed `commit-msg` hook is the hand-written shell hook; `pre-commit install --hook-type commit-msg` (or any install that writes the `commit-msg` hook) is never run in a clone, as it moves that hook to `commit-msg.legacy` and every commit fails on Windows. A plain `pre-commit install` writes only the `pre-commit` hook.
    - **Merges of `main`:** a conflict on a `**Last updated:**` line keeps the later of the two stamps.
    - **Re-chain commits:** a coordinator re-chain commit touches only the migration files and `uv.lock`, so the exemption from the restart-file check stays all-or-nothing.
  - *Amended 03.12.2026 in MKC-305 (decision 132; three review FAILs on late stamps on 01.12.2026 and three repeats on 02.12.2026):*
    - **Written times:** a "Last updated" line or log entry in `HANDOFF.md`, a lane file or the status doc is never later than the committer time of the branch commit that last wrote it. `scripts/pr_docs_report.py` checks it in the gate and in CI's `docs` job (`python3 scripts/pr_docs_report.py --base origin/main`, full history); a correcting commit clears a late line. `handoff/TEMPLATE.md` is not covered.
  - *Amended 03.12.2026 in MKC-396 (decision 142; wave 10: seven merges of `main` into open PRs, each with a conflict fix, a full gate and CI; the user: "we spend way too much time in reviews"):*
    - **Up to date only on a conflict:** see the branch protection change below.
    - **One writer for the status doc:** lanes never edit it; the coordinator writes it in the wave's coordinator PR. `scripts/pr_docs_report.py` fails a lane branch that changes it; its "the status doc names the ticket" check is a warning, on non-lane branches only.
    - **Docs-only gate:** when only `.md` files outside `backend/` changed since the last fully passing gate (which ran on a tree with no uncommitted code), `scripts/pre_pr.sh` skips the backend steps and carries that gate's pytest line forward, marked with its head. CI still runs every job.
    - **No temporary state in the status doc:** `scripts/check_handoff.py` fails on "in review", "for review", "under review", "waiting", "waits", "pending" and "awaiting" in its ticket sections.
    - **No PR-naming commit:** the restart file need not name the PR; `--pr <n>` checks the body only.
  - *Amended 03.12.2026 in MKC-401 (decision 162; wave 11: each ticket was gated, pushed and run through CI twice, once by the development agent and again after the mutation pass; the user's choice):*
    - **Mutation pass before the first push:** the test agent mutates the finished branch locally; its gap tests are committed before `scripts/pre_pr.sh` runs, so the first push is the version that goes to review (one gate, one push, one CI run).
    - **About 20 mutants, none for small tickets:** the cap stays at about 20; a ticket that changes only docs, or only one check script, has no mutation pass.
    - **No new pass after a FAIL fix:** a fix push after a review FAIL needs no new mutation pass unless the fix adds new production logic.
  - *Amended 06.12.2026 in MKC-495 (decision 200; the user, 05.12.2026 19:33: full throttle, replacing the one-ticket-at-a-time rule of 03.12.2026 that waves 11 and 12 followed):*
    - **Up to five lanes at once:** lanes develop in parallel in their own worktrees again.
    - **Local gates queue:** `scripts/pre_pr.sh` runs for one lane at a time, when the coordinator grants the slot (the PC's memory).
    - **Reviews and merges one at a time:** as before; each merge is deployed once the `ci` run on `main` is green.
    - **Merge turn:** every lane appends to design section 18 and the backlog, so each merge conflicts the other open PRs. Before the next PR's review or merge, the coordinator merges `main` into it, keeps both sides in number order, reruns the full gate there and updates the PR body. A lane whose rows sit between rows already on `main` can be pre-merged so it no longer conflicts.
  - *Amended 07.12.2026 in MKC-570 (decisions 279 to 281; the user: "we are wasting way too much time on testing"):*
    - **Selected tests while building:** `scripts/select_tests.py` picks the tests a change needs from the import graph (a shared file selects all of them, docs none). CI's `backend` job runs them on every PR push, and `scripts/pre_pr.sh` runs the same selection (`PRE_PR_FULL=1` forces the full suite).
    - **The full suite at review:** the coordinator adds the label `full-tests` when a PR is ready for review. CI's `backend-full` job then runs the whole suite on that PR, and on every push to `main`. The review agent starts only when `backend-full` passed on the head.
    - **No mutation pass, no drift pass:** the red tests and the review are the proof (decision 162 replaced; mutation passes move to the pre-eval hardening ticket, MKC-572). The review agent checks the docs against the head; the coordinator's docs-drift pass (decision 114) is dropped.
  - *Amended 07.12.2026 in MKC-585 (decision 282; the user: "1 hour just for handoff merging?"):*
    - **HANDOFF.md outside git:** the coordinator's restart file is `internal/HANDOFF.md` (gitignored), updated at once with no commit or PR. Where this ADR says `HANDOFF.md` above, it now means that file. The lane files stay in git. `scripts/check_handoff.py` and `scripts/pr_docs_report.py` no longer read it; a branch without a lane file needs no restart file in the repo.
    - **Docs-only PRs:** a PR that changes only `.md` files outside `backend/` gets no `full-tests` label and no review agent; the coordinator merges it with a merge commit once the required checks are green.
  - *Amended 10.12.2026 in MKC-647 (decision 303; the user: "No more hour long full suite runs"):*
    - **No full suite unless started by hand:** `backend-full` runs only on `workflow_dispatch`; the `full-tests` label is gone, and `publish` no longer needs `backend-full`. On a push to `main`, the `backend` job runs the tests selected against the first parent.
    - **Non-Python files:** a prompt, `models.yaml`, data, eval or deploy file selects the tests that name it, no longer the full suite; an unnamed file selects none.
    - **Review:** the review agent starts on green required checks on the head.
- **Branch protection on `main`:** PRs only; required CI checks (lint, types, tests, eval gate, Helm/kind); no force-push. A bot cannot formally approve its own PR, so the gate is green CI plus the review agent's verdict comment.
  - *Set 25.11.2026 in MKC-6 (decision 38):* the required checks are the `ci` jobs `backend`, `frontend`, `gitleaks`, `dependency-scan` and `docs`, pinned to the GitHub Actions app, with "branch must be up to date before merging". A PR branch that falls behind `main` must merge `main` in before it can be merged. The eval gate and Helm/kind checks are added with their tickets. `scripts/check_workflows.py` keeps the workflows free of `pull_request_target`, secrets and `paths` filters.
  - *Added 25.11.2026 in MKC-8 (decision 41):* the `ci` job `image` (Compose smoke test, image scan, multi-arch build) is a required check too. The job `publish` is not: it is skipped on PRs.
  - *Added 25.11.2026 in MKC-9 (decision 42):* the `ci` job `kind` (`helm lint --strict` and the kind smoke test) is a required check too.
  - *Changed 03.12.2026 in MKC-396 (decision 142):* "branch must be up to date before merging" is off (`required_status_checks.strict = false`, set by the user; the seven required checks are unchanged). A PR is updated from `main` only on a conflict, or after another PR with a migration or a `uv.lock` change merged when it carries one too. The `ci` run on `main` after each merge is the safety net: the coordinator approves the `production` gates only once it is green.
  - *Added 06.12.2026 in MKC-35 (decision 221 (4)):* the `ci` job `eval-gate` (the CI eval gate; it always runs and reads the changed files itself) is a required check too, since 18:32:50.
  - *Added 07.12.2026 in MKC-570 (decision 280):* the `ci` job `backend-full` is not a required check: it is skipped on a PR without the `full-tests` label, and a skipped required job counts as passed. The review agent requires it green on the head instead.
  - *Changed 10.12.2026 in MKC-647 (decision 303):* `backend-full` runs only when started by hand (`workflow_dispatch`); the review agent no longer requires it.

## Consequences

- A small amount of automation to build in Phase 0: the board setup, labels, issue and PR templates, and the branch protection. No mirror Action.
- The review verdicts and the ticket history are public evidence for the "agentic coding" review topic.
- No token or secret for the Turing repo is needed; the Turing repo has no issues of its own, and `scripts/check_readme.py` checks that the README links to the board and the issue list.
- Issue numbers and keys exist only in the home repo, so the `MKC-<n>` key in each commit is the link from Turing's history back to its ticket.
