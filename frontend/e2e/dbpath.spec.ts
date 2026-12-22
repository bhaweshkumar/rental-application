import { expect, test } from '@playwright/test'

// NFR-VUE-04: no route serves the database file. Runs against the dev server (chromium project)
// and the production build via `vite preview` (preview project); both proxy /api to the backend.
// /api paths are the backend's 404. Static-looking paths are 404 or the SPA shell (HTML), never a file.
const CASES: [string, number[]][] = [
  ['/rental_platform.db', [200, 404]],
  ['/backend/rental_platform.db', [200, 404]],
  ['/api/rental_platform.db', [404]],
  ['/api/v1/rental_platform.db', [404]],
]

for (const [path, statuses] of CASES) {
  test(`GET ${path} does not serve a database`, async ({ request }) => {
    const res = await request.get(path)
    const body = (await res.body()).toString('latin1')
    expect(statuses).toContain(res.status())
    expect(body.startsWith('SQLite format 3')).toBe(false)
    expect(res.headers()['content-type'] ?? '').not.toMatch(/sqlite|octet-stream/)
    expect(res.status() === 200 ? body : '<div id="app"').toContain('<div id="app"') // a 200 must be the SPA shell
  })
}
