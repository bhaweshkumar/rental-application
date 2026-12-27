import type { RouteLocationGeneric, RouteRecordRaw } from 'vue-router'

// REQ-802: old path pattern -> new path pattern. Params, query and hash carry over.
export const LEGACY_REDIRECTS: readonly (readonly [string, string])[] = [
  ['/', '/app'],
  ['/evaluate/new', '/app/deals/new'],
  ['/properties', '/app/deals'],
  ['/compare', '/app/deals/compare'],
  ['/evaluations/:id/history', '/app/deals/:id/history'],
  ['/evaluations/:id/history/:kind/:recordId', '/app/deals/:id/history/:kind/:recordId'],
  ['/evaluations/:id/activity', '/app/deals/:id/activity'],
  ['/evaluations/:id/:step', '/app/deals/:id/:step'],
  ['/settings', '/app/settings/integrations'],
  ['/app/settings', '/app/settings/integrations'],
]

export const legacyRedirectRoutes: RouteRecordRaw[] = LEGACY_REDIRECTS.map(([from, to]) => ({
  path: from,
  redirect: (r: RouteLocationGeneric) => ({
    path: to.replace(/:(\w+)/g, (_, k: string) => encodeURIComponent(String(r.params[k]))),
    query: r.query,
    hash: r.hash,
  }),
}))
