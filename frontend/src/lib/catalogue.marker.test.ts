import { describe, expect, it } from 'vitest'

import { marker } from './catalogue'

// MKC-41 mutation pass (test agent): only a code the operator printed reads "(stated)".
// A provenance the page does not know (empty, a typo, a future value) must never read as
// stated (AGENTS.md safety rule); the mutant `provenance !== 'inferred'` survived without this.

describe('marker (MKC-41)', () => {
  it('reads "(stated)" only for stated, "(inferred)" only for inferred', () => {
    expect(marker('stated')).toBe('(stated)')
    expect(marker('inferred')).toBe('(inferred)')
    for (const unknown of ['', 'Stated', 'printed', 'derived']) {
      expect(marker(unknown)).toBe('(provenance missing)')
    }
  })
})
