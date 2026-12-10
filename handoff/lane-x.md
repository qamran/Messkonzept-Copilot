# Lane X: records PDF link

**Last updated:** 10.12.2026, 23:01

- **Tickets, in order:** `MKC-657`
- **Branch and worktree:** `mkc-657-records-pdf-link`
- **Owns:** `frontend/src/components/review/RecordsPanel.tsx`
- **Decision numbers:** none
- **Status doc:** never edited by a lane (decision 142)

## In progress

- `MKC-657` (#657): `RecordCard` renders the shared `SourceLink` (stored PDF, the record's `document_hash`, page `body.source.page`) only when the page is a number; the red test is green. No backend change (the records API already returns `document_hash`). Next: gate, PR, `Testing`.

## Next steps

1. Development agent runs the gate, opens the PR and sets #657 to `Testing`.

## Recent log

- **10.12.2026 23:01** Development agent: `SourceLink` in `RecordCard` (commit `bf9c1234`); frontend lint, typecheck, tests and build green.
- **10.12.2026 22:56** Test agent: red test committed (stored-PDF button at the record's page; no link without a page).
