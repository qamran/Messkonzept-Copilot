import { within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { E6 } from '@/test/evalReportFixtures'
import { E1_NOW, extra, showReports, variant } from '@/test/evalReportMeaning'
import { suiteRegion } from '@/test/evalReportsPage'

// MKC-616 red tests (test agent), issue #616 item 2: each prompt version is a link that opens
// that prompt on the Models page. Pinned: a plain `<a>` named by the version as written
// (`extract_system.v1`, `infer_lbs.db3`) with `href` `/admin/models?tab=prompts&prompt=<id>`,
// where `<id>` is the version without its last `.v<n>` or `.db<n>` (the Models page's prompt id).

describe('EvalReportsPage: prompt versions link to the Models page (MKC-616 item 2)', () => {
  it('links each file version to its prompt', () => {
    showReports(extra(E1_NOW))
    const e1 = suiteRegion('E1')
    expect(within(e1).getByRole('link', { name: 'extract_system.v1' })).toHaveAttribute(
      'href',
      '/admin/models?tab=prompts&prompt=extract_system',
    )
    expect(within(e1).getByRole('link', { name: 'read_diagram.v1' })).toHaveAttribute(
      'href',
      '/admin/models?tab=prompts&prompt=read_diagram',
    )
    // the row still reads as before (MKC-595.14)
    expect(e1).toHaveTextContent(/prompt versions?:?\s*extract_system\.v1/i)
  })

  it('links an override version (`.db<n>`) to the same prompt', () => {
    showReports(extra(variant(E6, '081220261200-e6.json', { prompt_versions: ['infer_lbs.db3'] })))
    expect(within(suiteRegion('E6')).getByRole('link', { name: 'infer_lbs.db3' })).toHaveAttribute(
      'href',
      '/admin/models?tab=prompts&prompt=infer_lbs',
    )
  })

  it('has no prompt link when a report used no prompt', () => {
    showReports(extra(variant(E1_NOW, E1_NOW.file, { prompt_versions: [] })))
    const e1 = suiteRegion('E1')
    const links = within(e1)
      .queryAllByRole('link')
      .filter((link) => (link.getAttribute('href') ?? '').startsWith('/admin/models'))
    expect(links).toHaveLength(0)
    expect(e1).toHaveTextContent(/prompt versions?:?\s*none/i)
  })
})
