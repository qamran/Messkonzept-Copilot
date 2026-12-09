import type { SiteFacts } from '@/lib/advisor'

// MKC-595.5: the Advisor's example sites. All synthetic (AGENTS.md data rules), modelled on the
// public demo's sites (backend `mkc.api.public.DEFAULT_SITES`). A chip fills the description
// and the facts card with no request; the operator is the one chosen on the page.

export interface ExampleSite {
  id: string
  /** The chip's short label. */
  label: string
  /** The full title, shown under the chips. */
  title: string
  /** A synthetic site description, as a user would type it. */
  description: string
  facts: Omit<SiteFacts, 'operator_id'>
}

const BASE = { battery: { present: false, inverter: null }, sve: [], extra_households: 0, unknown: [], out_of_scope: [] }
const PV = { kwp: 9.5, feed_in: 'surplus', generation_metered: false } as const

export const EXAMPLE_SITES: ExampleSite[] = [
  {
    id: 'pv-meter',
    label: 'PV + generation meter',
    title: 'Synthetic house: 9.5 kWp PV with surplus feed-in and its own generation meter',
    description: 'Einfamilienhaus mit 9,5 kWp PV-Anlage, Überschusseinspeisung und eigenem Erzeugungszähler.',
    facts: { ...BASE, pv: { ...PV, generation_metered: true } },
  },
  {
    id: 'pv-meter-open',
    label: 'PV, meter not known',
    title: 'Synthetic house: 9.5 kWp PV with surplus feed-in, generation meter not yet known',
    description: 'Einfamilienhaus mit 9,5 kWp PV-Anlage und Überschusseinspeisung. Ob ein Erzeugungszähler kommt, ist offen.',
    facts: { ...BASE, pv: { ...PV, generation_metered: null }, unknown: ['pv.generation_metered'] },
  },
  {
    id: 'pv-battery',
    label: 'PV + battery',
    title: 'Synthetic house: 9.5 kWp PV with surplus feed-in and a battery on the PV inverter',
    description: 'Einfamilienhaus mit 9,5 kWp PV-Anlage, Überschusseinspeisung und Batteriespeicher am PV-Wechselrichter.',
    facts: { ...BASE, pv: PV, battery: { present: true, inverter: 'shared' } },
  },
  {
    id: 'wallbox',
    label: 'Wallbox, no PV',
    title: 'Synthetic house: a wallbox under Paragraph 14a, Modul 2, and no PV',
    description: 'Einfamilienhaus ohne PV-Anlage mit einer Wallbox nach §14a EnWG, Modul 2.',
    facts: { ...BASE, pv: null, sve: [{ type: 'wallbox', modul14a: 2 }] },
  },
]

/** The example's facts for the chosen operator (a fresh copy, so an edit never changes it). */
export function exampleFacts(site: ExampleSite, operatorId: string): SiteFacts {
  return structuredClone({ operator_id: operatorId, ...site.facts })
}
