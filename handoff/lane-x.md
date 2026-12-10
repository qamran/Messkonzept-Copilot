# Lane X: records PDF link

**Last updated:** 10.12.2026, 22:56

- **Tickets, in order:** `MKC-657`
- **Branch and worktree:** `mkc-657-records-pdf-link`
- **Owns:** `frontend/src/components/review/RecordsPanel.tsx`
- **Decision numbers:** none
- **Status doc:** never edited by a lane (decision 142)

## In progress

- `MKC-657` (#657): red test written (`frontend/src/pages/ReviewPage.records.pdfLink.test.tsx`); the records API already returns `document_hash`, so no backend change. Development agent next: render `SourceLink` in `RecordCard`.

## Next steps

1. Development agent makes the red test green, runs the gate, opens the PR.

## Recent log

- **10.12.2026 22:56** Test agent: red test committed (stored-PDF button at the record's page; no link without a page).
