# Lane W: selector precision

**Last updated:** 10.12.2026 23:16

- **Tickets, in order:** `MKC-656`
- **Branch and worktree:** `mkc-656-selector-precision`
- **Owns:** `scripts/select_tests.py` and its tests
- **Decision numbers:** 310 (311 and 312 not used)
- **Status doc:** never edited by a lane (decision 142)

## In progress

- `MKC-656` (`#656`): the development agent changes two of the test agent's real-file assertions (measured counts, reasons in the PR body), then fixes `scripts/select_tests.py`.

## Next steps

1. Development agent: the selector fix, the runbook line and decision 310, then the gate, the PR and `Testing`.

## Recent log

- **10.12.2026 23:16** Development agent: `models.yaml` bound 100 to 350 (the sound set is 325) and `test_cli.py` swapped for `test_cli_release_error_508.py` (`test_cli.py` names `items.yaml`); still 5 red on the old selector.
- **10.12.2026 22:56** Test agent: red tests for MKC-656 written; 5 fail for the right reasons.
