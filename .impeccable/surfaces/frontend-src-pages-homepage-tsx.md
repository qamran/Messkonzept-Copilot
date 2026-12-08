---
version: 1
slug: "frontend-src-pages-homepage-tsx"
primary_target: "frontend/src/pages/HomePage.tsx"
related_targets: []
---

# Surface: Home (`/`)

Scope: the `/` route inside AppShell. Two states. Signed out: Persuade. Signed in: Operate.

Audience: MSB / grid-connection staff, installers, capstone reviewers (signed out); daily users and admins (signed in).
Action: signed out, "Try the public demo" (/demo), then "Sign in" (/sign-in). Signed in, Advisor and Catalogue; admins also the Open work panel (Review, Runs, Advisor rules) and the first-run panel on an empty catalogue.
Proof: one catalogue entry (Stromnetz Berlin, Messkonzept 2 Überschusseinspeisung ohne Erzeugungsmessung, LBS 9992000000042, stated, p. 11), a synthetic site's advisor answer, the approval step, stated vs inferred. Static, labelled content; no API call signed out.
Constraints: world fixed (DESIGN.md, direction B). No customers, logos, partnerships, coverage of all operators, pricing, accuracy figures or legal advice. Keep routes, roles and accessible names.

## Direction contract

THESIS: The page is one answer traced to its page. It refuses the category default of a headline over feature cards; the worked example is the proof and sits in the first viewport.
OWN-WORLD: Direction B Control room: slate tonal layers, hairlines, panels with a raised header and 2 px amber top line, amber only on the primary action and attention, LBS codes in Plex Mono with stated/inferred tags, 2 px corners, no shadows.
STORY: The visitor sees what the tool does, sees one real catalogue entry carried from the operator's PDF page to an approved record to an advisor answer, understands stated vs inferred, and opens the demo.
FIRST VIEWPORT: Desktop: a 5/7 split; left, the h1 promise, the product line, the amber "Try the public demo" button and the outline "Sign in"; right, the "Worked example" panel with the four-stage trace (PDF page, record, approval, answer) as a connected vertical chain. Mobile: the same, stacked, the actions above the panel.
FORM: established-world surface, structure 1 of my list (trace chain beside the promise); seed: none (pinned) "This is a refinement inside that world, not a new look."
FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
