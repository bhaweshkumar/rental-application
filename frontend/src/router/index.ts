import { createRouter, createWebHistory } from 'vue-router'

import { isStep } from '@/steps'

declare module 'vue-router' {
  interface RouteMeta {
    section?: 'home' | 'evaluate' | 'properties' | 'settings'
    title?: string
  }
}

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    { path: '/', name: 'home', component: () => import('@/views/HomeView.vue'), meta: { section: 'home', title: 'Home' } },
    {
      path: '/evaluate/new',
      name: 'evaluate-new',
      component: () => import('@/views/EvaluateNewView.vue'),
      meta: { section: 'evaluate', title: 'Evaluate Property' },
    },
    {
      path: '/properties',
      name: 'properties',
      component: () => import('@/views/PropertiesView.vue'),
      meta: { section: 'properties', title: 'My Properties' },
    },
    { path: '/compare', name: 'compare', component: () => import('@/views/CompareView.vue'), meta: { section: 'properties', title: 'Compare' } },
    {
      path: '/evaluations/:id/history',
      name: 'evaluation-history',
      component: () => import('@/views/HistoryView.vue'),
      meta: { section: 'properties', title: 'History' },
    },
    {
      path: '/evaluations/:id/history/:kind/:recordId',
      name: 'analysis-snapshot',
      component: () => import('@/views/SnapshotView.vue'),
      meta: { section: 'properties', title: 'Saved record' },
    },
    {
      path: '/evaluations/:id/activity',
      name: 'evaluation-activity',
      component: () => import('@/views/ActivityView.vue'),
      meta: { section: 'properties', title: 'Activity' },
    },
    {
      path: '/evaluations/:id/:step',
      name: 'evaluation',
      component: () => import('@/views/EvaluationStepView.vue'),
      meta: { section: 'properties', title: 'Evaluation' },
    },
    { path: '/settings', name: 'settings', component: () => import('@/views/SettingsView.vue'), meta: { section: 'settings', title: 'Settings' } },
    { path: '/:pathMatch(.*)*', name: 'not-found', component: () => import('@/views/NotFoundView.vue'), meta: { title: 'Not found' } },
  ],
})

// A global guard (not beforeEnter) so param-only changes between steps are validated too.
router.beforeEach((to) =>
  to.name === 'evaluation' && !isStep(to.params.step)
    ? { name: 'evaluation', params: { id: to.params.id, step: 'property' }, replace: true }
    : true,
)

export default router
