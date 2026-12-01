# Messkonzept vocabulary: meter purposes, directions, component kinds

What the codes of a Messkonzept record mean (`MesskonzeptDraft` in `backend/src/mkc/extraction/draft.py`, design section 7). Written for the people who verify gold in the review page and for anyone reading the data (MKC-30.18, the user's request of 01.12.2026).

- The short meanings in the first two columns of each table are the ones the review form shows under the purpose and kind selects. They come from one file, `frontend/src/lib/messkonzept-enums.json`; a test (`backend/tests/review/test_vocabulary_doc.py`) keeps this page equal to it.
- Operator wordings are short labels as printed, cited by document and page. Nothing else is copied from the PDFs.
- "General practice" marks background that the two operator catalogues do not state.

## Meter purposes (`Purpose`)

| Purpose | Meaning | Operator labels | Typical uses | Not to be confused with |
|---|---|---|---|---|
| `Bezug` | Measures only the energy the site draws from the grid. | Berlin `Z`: "Messeinrichtungen zur Erfassung von sonstigen Verbräuchen" | Consumption with no generation behind the meter, such as a flat or a heat pump tariff meter without feed-in. | `Zweirichtung`: a `Bezug` meter counts one direction only. |
| `Einspeisung` | Measures only the energy the site feeds into the grid. | No legend label of its own in either catalogue. | Full feed-in (Volleinspeisung): a plant that feeds all its energy into the grid. | `Zweirichtung`: when the grid meter counts both directions, it is `Zweirichtung`, even if the concept is about feed-in. |
| `Zweirichtung` | Measures both directions at one point, energy drawn from and fed into the grid, in separate registers. | Berlin `Z1`: "Messeinrichtungen zur Erfassung der Einspeisung/Entnahme" | The grid-connection meter of a site with its own generation (surplus feed-in, Überschusseinspeisung). | `Einspeisung` and `Bezug`: one direction each. |
| `Erzeugung` | Measures what a generating plant produces, at the plant, before any of it is used on site. | Berlin `Z2`: "Messeinrichtungen zur Erfassung der Erzeugung" | The generation meter of a PV or CHP plant whose output is paid for or reported (EEG, KWKG). | `Abgrenzung`: `Erzeugung` counts what one plant produces; `Abgrenzung` separates an amount for different billing. |
| `Abgrenzung` | Separates an amount of energy that is billed or credited differently from the rest of the site. | Berlin `Z3`: "Messeinrichtungen zur Erfassung von abzugrenzenden Energiemengen" | General practice: separating two plants under different support rules (EEG, KWKG), a third party's consumption (Drittmengenabgrenzung), energy passed on to others. | `Erzeugung` (see above). |
| `sVE` | Measures a controllable consumer (§ 14a EnWG), such as a heat pump or wallbox, on its own. | Berlin `Zsv`: "Messeinrichtungen für steuerbare Verbrauchseinrichtung" | A heat pump or wallbox with its own meter for a reduced grid fee under § 14a EnWG. | The components `SV` and `sVE`: the device itself, not its meter. |
| `Summenzähler` | Adds up the energy of several meters or plants behind it into one total. | No legend label; Berlin concept 6 names it in its title (decision 92). | Several plants or units behind one total meter. | `Zweirichtung`: Berlin's legend calls the meter `Z1`; the sum role comes from the concept, not the legend. |

## Directions (`directions`)

| Direction | Meaning |
|---|---|
| `Bezug` | Energy flows from the grid into the site (drawing, consumption). |
| `Einspeisung` | Energy flows from the site into the grid (feed-in). |

- A meter records every direction it counts: a `Zweirichtung` meter has both, a `Bezug` meter only `Bezug`, an `Erzeugung` meter usually only `Einspeisung`.
- Reading the drawings (general practice): an arrow at a meter pointing towards the grid is `Einspeisung`, one pointing away from the grid is `Bezug`; two arrows mean both.
- A sensor's arrow is different: SachsenNetze's legend says it shows the flow direction to be prevented ("Pfeilrichtung = zu verhindernde Energieflussrichtung", page 9). It is never a meter direction.

## Component kinds (`ComponentKind`)

| Kind | Meaning | Typical drawing | Operator labels |
|---|---|---|---|
| `G` | A generating plant, such as PV modules or a CHP unit. | A symbol labelled `G`. | Berlin `G`: "Generator (Erzeugungsanlage)" |
| `B` | A battery storage system. | A symbol labelled `B`. | Berlin `B`: "Batteriespeicher" |
| `WR` | An inverter: turns the direct current of a plant or battery into grid alternating current. | A square split by a diagonal, with = and ~; often no label. | No legend label in either catalogue; recorded wherever the symbol is drawn (the user's ruling, decision 102 (13)). |
| `SE` | A control unit through which the grid operator steers a controllable consumer. | A box labelled `SE`. | Berlin `SE`: "Steuereinheit für steuerbare Verbrauchseinrichtung"; SachsenNetze `SE`: "Steuereinrichtung" |
| `SV` | A controllable consumer (§ 14a EnWG), such as a heat pump or wallbox. | A symbol labelled `SV`. | Berlin `SV`: "steuerbare Verbrauchseinrichtung" |
| `sVE` | A controllable consumer as SachsenNetze labels it; the same kind of device as SV. | A symbol labelled `sVE`. | SachsenNetze `sVE`: "steuerbare Verbrauchseinrichtung" |
| `S` | An energy-flow direction sensor; a device, never a meter. | A symbol labelled `S` (SachsenNetze: `S` with a subscript). | Berlin `S`: "Energieflussrichtungssensor"; SachsenNetze `S`: "Energieflusssensor" |

- `attached_to` names the meter a device hangs on (`Z1`, `Z2`, …), never another device such as `S`.

## Operator legends mapped to our codes

The legend is read by code (`mkc.extraction.legend`, decision 90); the "Our code" column is what that reader assigns.

### Stromnetz Berlin

"Messkonzepte", Ausgabe September 2026, page 3, section "Bezeichnungen" (document sha256 `4e12c90faeb35383…`).

| Label | Wording as printed | Meter or device | Our code |
|---|---|---|---|
| `Z1` | Messeinrichtungen zur Erfassung der Einspeisung/Entnahme | meter | purpose `Zweirichtung` |
| `Z2` | Messeinrichtungen zur Erfassung der Erzeugung | meter | purpose `Erzeugung` |
| `Z3` | Messeinrichtungen zur Erfassung von abzugrenzenden Energiemengen | meter | purpose `Abgrenzung` |
| `vZ` | virtuelle Messeinrichtungen | meter | none (a virtual meter, computed, no purpose of ours) |
| `Zsv` | Messeinrichtungen für steuerbare Verbrauchseinrichtung | meter | purpose `sVE` |
| `Z` | Messeinrichtungen zur Erfassung von sonstigen Verbräuchen | meter | purpose `Bezug` |
| `S` | Energieflussrichtungssensor | device | kind `S` |
| `SE` | Steuereinheit für steuerbare Verbrauchseinrichtung | device | kind `SE` |
| `SV` | steuerbare Verbrauchseinrichtung | device | kind `SV` |
| `G` | Generator (Erzeugungsanlage) | device | kind `G` |
| `B` | Batteriespeicher | device | kind `B` |
| `LBS` | the concept's LBS code line | neither | left out: it names the concept's code (field `lbs`), not equipment |

### SachsenNetze

"Standard-Messkonzepte in Niederspannung", 09/2025, page 9, section "Legende Komponenten". Source: the page as read on 30.11.2026 for MKC-26 (labels and wordings in `backend/tests/extraction/test_legend_layouts.py`).

| Label | Wording as printed | Meter or device | Our code |
|---|---|---|---|
| `Z` (subscripts 1, 2, 3, n) | zu definierende Messstelle | meter | none: the purpose is set per concept |
| `Z` (subscript n) | optionale Messstelle | meter | none (the reader keeps the first `Z`) |
| `S` (subscript 1) | Energieflusssensor | device | kind `S` |
| `SE` | Steuereinrichtung | device | kind `SE` |
| `GW` | Smart Meter Gateway | device | none: no kind of ours |
| `sVE` | steuerbare Verbrauchseinrichtung | device | kind `sVE` |
| `EMS` | Energie Management System | device | none: no kind of ours |

## Not representable yet

- **The customer's ordinary loads** ("Verbrauchseinrichtungen des Anschlussnehmers"): `ComponentKind` has `SV` and `sVE` for controllable loads only, so an ordinary load has no kind. The user's ruling (01.12.2026, decision 102 (17)): it is not recorded in this gold pass, because adding a kind would change the shared `MesskonzeptDraft` that the extractor under test uses; a later extraction ticket changes the schema, the extractor, the gold and SachsenNetze together.
- **Smart Meter Gateway and Energie Management System** (SachsenNetze `GW`, `EMS`): no kind of ours; left out.
