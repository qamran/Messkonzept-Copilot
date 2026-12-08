# Product

<!-- impeccable:product-schema 1 -->

> Written from the repository (AGENTS.md, the design doc `docs/superpowers/specs/241120261330-messkonzept-copilot-design.md`) and the coordinator's landing-page brief of 08.12.2026. No interview ran: the agent that wrote it had no way to ask the user. Facts marked *(inferred)* come from the brief alone and wait for the user's confirmation.

## Platform

web

## Users

- **Primary:** metering and grid-connection staff at a Messstellenbetreiber (MSB), a Verteilnetzbetreiber (VNB) or an energy-IT service provider who work across several grid areas. They need the LBS-level view: which Lokationsbündel a site needs, and what each operator calls the matching concept.
- **Secondary:** installers (Elektrofachbetriebe) who want a pre-check before they submit an application.
- **Operator / expert user:** the person who runs extractions and approves records (role `admin`). In the demo that is the user, acting for the fictional company "Stadtwerke Musterstadt Messtechnik GmbH".
- **Public visitor:** recruiters and reviewers of an AI-engineering capstone. They see a read-only demo without signing in.
- They know the domain terms (Zählerplatz, Erzeugungsmessung, Überschusseinspeisung) and are sceptical that a language model can be trusted with it *(inferred from the brief)*.

## Product Purpose

German grid operators publish their Messkonzepte (metering concepts for PV, batteries, heat pumps, wallboxes and §14a EnWG devices) as long PDFs, each in its own layout and numbering. Messkonzept-Copilot:

1. reads those PDFs and turns every concept into a structured record keyed by the BDEW LBS code (Lokationsbündelstruktur), with a page citation;
2. holds each record until a person approves it; only approved records enter the catalogue;
3. runs a site advisor: it takes a household site's facts and recommends the matching Messkonzept for that operator, with the LBS code, page citations and (from Phase 7) the legal reasons.

Success: a user gets the right Messkonzept for a site, with a citation they can check in the operator's PDF.

## Positioning

The proof is the citation. Every recommendation points to a page in the operator's own PDF, and every LBS code is tagged STATED (the operator printed it) or INFERRED (the system derived it). An inferred code is never shown as if the operator had stated it. No other tool turns operator Messkonzept PDFs into comparable LBS-keyed data (prior-art check, design doc section 1).

## Operating Context

- Signed-out visitors use the public demo (`/demo`): synthetic example sites, the catalogue and comparison, no model calls on the page.
- Signed-in users use the Advisor (`/advisor`) and the Catalogue (`/catalogue`).
- Admins also run extractions (`/runs`), approve drafts in Review (`/review`), and verify advisor rules (`/advisor/rules`), with evaluation pages under `/eval`.
- Sign-in is Clerk; the role comes from the user's public metadata.

## Capabilities and Constraints

- Today one operator (Stromnetz Berlin) is in the catalogue; SachsenNetze is the second target. The product does not cover "all" German operators.
- Household sites only: PV (surplus or full feed-in), battery, heat pump or wallbox under §14a EnWG (Modul 1 or 2), an extra household. No medium voltage or commercial sites, no §14a Modul 3, no submission to operators, no MaKo/EDIFACT.
- No record enters the catalogue without human approval. No recommendation without a citation.
- All sites are synthetic; the company is fictional. No real customer or personal data. No operator PDFs in the repo.

## Brand Commitments

- Name: Messkonzept-Copilot.
- Voice: precise, technical, calm, German domain terms where the domain uses them. No hype, no "revolutionise", no AI sparkle *(from the brief)*.
- Visual direction B "Control room" was chosen by the user (plan `docs/superpowers/plans/081220261410-mkc-595-ui-direction-b.md`); see DESIGN.md.

## Evidence on Hand

- A real catalogue entry: Stromnetz Berlin, "Messkonzept 2 Überschusseinspeisung ohne Erzeugungsmessung", LBS 9992000000042, STATED, p. 11 *(from the brief)*.
- Synthetic advisor examples served by the public demo (`frontend/src/pages/demo`).
- **Absent, never to be fabricated:** production customers, logos, testimonials, operator partnerships, pricing, accuracy percentages, legal advice.

## Product Principles

1. Show the source, not an adjective: every claim on screen carries its page.
2. A person decides what enters the catalogue.
3. Never blur STATED and INFERRED.
4. Synthetic and labelled as such wherever example data appears.

## Accessibility & Inclusion

- Light and dark themes both work; text pairs were checked at 4.5:1 or more (`frontend/src/index.css`).
- Status is never carried by colour alone (StatusBadge shapes, the dashed "inferred" mark).
