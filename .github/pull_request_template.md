## MKC-<n>: <title>

Closes #<issue>

Head: `<sha>` <!-- the head commit; scripts/pr_docs_report.py checks it -->

### What changed
<!-- one or two sentences -->

### Commits
<!-- every non-merge commit of the branch: `<sha>` <subject> (scripts/pr_docs_report.py checks the list) -->
- `<sha>` <subject>

### Success criteria
<!-- copy the ticket's checklist; tick each item and point to the evidence -->
- [ ] <criterion> — evidence: <test name / command output / link>

### Test evidence
<!-- commands run and their result; a docs-only gate names the green gate its pytest line was carried from -->

### Docs updated

- [ ] Design doc decision log / ADR updated, or not needed because: <reason>
- [ ] A lane PR touches no status-doc line (the coordinator writes it, decision 142); a coordinator PR's status doc is current

### Review agent (Fable) verdict
<!-- filled in by the review agent: pass / fail with findings -->
