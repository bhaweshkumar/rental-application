import { afterEach, describe, expect, it, vi } from 'vitest'

import { ApiError, archiveProperty, convertDealToProperty, createListing, createProperty, createUnit, endLease, createLease, updateLease, listUnitLeases, endListing, listProperties, listUnitListings, setUnitStatus, updateListing, updateProperty, updateUnit, createEvaluation, importPropertyCsv, getEvaluation, listEvaluations, updateEvaluation } from '../client'

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })

const mockFetch = (impl: () => Promise<Response>) => {
  const fn = vi.fn<(url: string, init: RequestInit) => Promise<Response>>(impl)
  vi.stubGlobal('fetch', fn)
  return fn
}

const failure = async (promise: Promise<unknown>) => {
  try {
    await promise
  } catch (e) {
    return e as ApiError
  }
  throw new Error('expected rejection')
}

afterEach(() => vi.unstubAllGlobals())

describe('api client', () => {
  it('importPropertyCsv sends dry_run only for a preview', async () => {
    const fetchMock = mockFetch(async () => json({ success: true, data: { imported: [], skipped: [], failed: [] }, error: null }))
    const f = new File(['address\n1 A'], 'p.csv')
    await importPropertyCsv(f, { dryRun: true })
    await importPropertyCsv(f)
    expect(fetchMock.mock.calls.map((c) => c[0])).toEqual(['/api/v1/imports/property-csv?dry_run=true', '/api/v1/imports/property-csv'])
  })

  it('unwraps the envelope data on success', async () => {
    const data = { items: [], counts: { total: 0, incomplete: 0 } }
    const fetchMock = mockFetch(async () => json({ success: true, data, error: null }))
    expect(await listEvaluations()).toEqual(data)
    expect(fetchMock).toHaveBeenCalledWith('/api/v1/evaluations', expect.objectContaining({ method: 'GET' }))
  })

  it('sends JSON bodies and encodes ids', async () => {
    const fetchMock = mockFetch(async () => json({ success: true, data: { id: 'a/b' }, error: null }))
    await createEvaluation({ name: 'n', address: 'a' })
    expect(fetchMock.mock.calls[0]![1]).toMatchObject({ method: 'POST', body: '{"name":"n","address":"a"}' })
    await getEvaluation('a/b')
    expect(fetchMock.mock.calls[1]![0]).toBe('/api/v1/evaluations/a%2Fb')
  })

  it('throws ApiError with field details on 422', async () => {
    const detail = [{ field: 'body → name', message: 'String should have at least 1 character', type: 'string_too_short' }]
    mockFetch(async () =>
      json({ success: false, data: null, error: { code: 'VALIDATION_ERROR', message: 'Request payload validation failed.', detail } }, 422),
    )
    const error = await failure(createEvaluation({ name: '', address: 'a' }))
    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({ status: 422, code: 'VALIDATION_ERROR', detail })
  })

  it('exposes revision numbers on a 409 REVISION_CONFLICT', async () => {
    const conflict = { code: 'REVISION_CONFLICT', deal_id: 'x', expected_revision: 1, current_revision: 2 }
    mockFetch(async () =>
      json({ success: false, data: null, error: { code: 'REVISION_CONFLICT', message: 'REVISION_CONFLICT', detail: [conflict] } }, 409),
    )
    const error = await failure(updateEvaluation('x', { expected_revision: 1, inputs: {} }))
    expect(error.status).toBe(409)
    expect(error.code).toBe('REVISION_CONFLICT')
    expect(error.detail[0]).toMatchObject({ current_revision: 2, expected_revision: 1 })
  })

  it('maps a network failure to code NETWORK', async () => {
    mockFetch(async () => {
      throw new TypeError('Failed to fetch')
    })
    expect(await failure(listEvaluations())).toMatchObject({ status: 0, code: 'NETWORK', detail: [] })
  })

  it('handles a non-JSON error response', async () => {
    mockFetch(async () => new Response('<html>Bad gateway</html>', { status: 502, statusText: 'Bad Gateway' }))
    expect(await failure(listEvaluations())).toMatchObject({ status: 502, code: 'HTTP_502', message: 'Bad Gateway' })
  })

  it('rejects a non-JSON success response', async () => {
    mockFetch(async () => new Response('ok', { status: 200 }))
    expect(await failure(listEvaluations())).toMatchObject({ code: 'INVALID_RESPONSE' })
  })

  it('property, unit and listing calls hit the Phase 31 routes', async () => {
    const fetchMock = mockFetch(async () => json({ success: true, data: {}, error: null }))
    await listProperties({ archived: true, offset: 50, limit: 25 })
    await listProperties()
    await createProperty({ name: 'A', address: 'B' })
    await updateProperty('p 1', { name: 'C' })
    await archiveProperty('p1')
    await createUnit('p1', { label: 'U1' })
    await updateUnit('u1', { beds: 2 })
    await setUnitStatus('u1', 'offline')
    await createListing('u1', { asking_rent: 1500, available_on: '2026-12-01', channels: [], description: null })
    await updateListing('l1', { asking_rent: 1450 })
    await endListing('l1', 'rented')
    await listUnitListings('u1')
    await convertDealToProperty('d1')
    expect(fetchMock.mock.calls.map((c) => `${c[1].method} ${c[0]}`)).toEqual([
      'GET /api/v1/properties?archived=true&offset=50&limit=25',
      'GET /api/v1/properties',
      'POST /api/v1/properties',
      'PATCH /api/v1/properties/p%201',
      'POST /api/v1/properties/p1/archive',
      'POST /api/v1/properties/p1/units',
      'PATCH /api/v1/units/u1',
      'POST /api/v1/units/u1/status',
      'POST /api/v1/units/u1/listings',
      'PATCH /api/v1/listings/l1',
      'POST /api/v1/listings/l1/end',
      'GET /api/v1/units/u1/listings',
      'POST /api/v1/evaluations/d1/convert-to-property',
    ])
    expect(JSON.parse(String(fetchMock.mock.calls[7]![1].body))).toEqual({ status: 'offline' })
    expect(JSON.parse(String(fetchMock.mock.calls[10]![1].body))).toEqual({ reason: 'rented' })
  })

  it('lease calls hit the Phase 32 routes', async () => {
    const fetchMock = mockFetch(async () => json({ success: true, data: {}, error: null }))
    await createLease('u1', { tenant_name: 'T', start_on: '2027-01-01', monthly_rent: 1500 })
    await listUnitLeases('u1')
    await updateLease('l 1', { monthly_rent: 1600 })
    await endLease('l1', 'terminated')
    expect(fetchMock.mock.calls.map((c) => `${c[1].method} ${c[0]}`)).toEqual([
      'POST /api/v1/units/u1/leases',
      'GET /api/v1/units/u1/leases',
      'PATCH /api/v1/leases/l%201',
      'POST /api/v1/leases/l1/end',
    ])
    expect(JSON.parse(String(fetchMock.mock.calls[3]![1].body))).toEqual({ reason: 'terminated' })
  })

  it('maps lease error codes from the envelope', async () => {
    mockFetch(async () =>
      json({ success: false, data: null, error: { code: 'LEASE_NOT_ACTIVE', message: 'LEASE_NOT_ACTIVE', detail: [] } }, 409),
    )
    expect(await failure(endLease('l1', 'completed'))).toMatchObject({ status: 409, code: 'LEASE_NOT_ACTIVE' })
  })
})
