import { mkdtempSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'

import { credentialPath, proxyHeaders } from '../../vite.credential'

describe('vite credential proxy headers', () => {
  it('reads the trimmed secret from LOCAL_CREDENTIAL_PATH', () => {
    const file = join(mkdtempSync(join(tmpdir(), 'cred-')), 'c')
    writeFileSync(file, 'abc123\n')
    expect(proxyHeaders({ LOCAL_CREDENTIAL_PATH: file })).toEqual({
      'X-Rental-Local-Credential': 'abc123',
    })
  })

  it('returns no header when the file is missing', () => {
    expect(proxyHeaders({ LOCAL_CREDENTIAL_PATH: '/nonexistent/x/cred' })).toEqual({})
  })

  it('defaults to XDG_CONFIG_HOME then HOME/.config', () => {
    expect(credentialPath({ XDG_CONFIG_HOME: '/x' })).toBe('/x/rental-application/local-credential')
    expect(credentialPath({ HOME: '/h' })).toBe('/h/.config/rental-application/local-credential')
  })
})
