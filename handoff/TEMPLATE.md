# Lane X: lane name

**Last updated:** 07.12.2026, 15:40

Copy this file to `handoff/lane-<x>.md` when a lane starts (decision 61). Only this lane's agents write it; the coordinator keeps `internal/HANDOFF.md` (outside git). Times are local time (CET) from git and GitHub, never estimated.

- **Tickets, in order:** `MKC-<n>` → `MKC-<n>`
- **Branch and worktree:** `mkc-<n>-<slug>`
- **Owns:** the packages of this lane (AGENTS.md "Parallel lanes")
- **Decision numbers:** the lane's block in the status doc
- **Status doc:** never edited by a lane (decision 142); the lane's state and its facts for the coordinator's status-doc section go in this file

## In progress

- `MKC-<n>` (`#<issue>`): status, sub-issues, the test agent's red commit, what is being built now.

## Next steps

1. The next step of this lane, or what it waits on.

## Recent log

- **dd.MM.yyyy HH:mm** What happened, newest first, with numbers copied from tool output.
