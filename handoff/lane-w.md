# Lane W: selector precision

**Last updated:** 10.12.2026 22:56

- **Tickets, in order:** `MKC-656`
- **Branch and worktree:** `mkc-656-selector-precision`
- **Owns:** `scripts/select_tests.py` and its tests
- **Decision numbers:** none used
- **Status doc:** never edited by a lane (decision 142)

## In progress

- `MKC-656` (`#656`): the test agent's red tests are in `backend/tests/test_select_tests_656.py` (5 red, 1 green soundness case). The development agent fixes `scripts/select_tests.py` next.

## Next steps

1. Development agent: guard the naming-apart rule (stem equals folder), stop `mkc.cli` widening `eval/e4/items.yaml`, state the pair rule in the module docstring.

## Recent log

- **10.12.2026 22:56** Test agent: red tests for MKC-656 written; 5 fail for the right reasons.
