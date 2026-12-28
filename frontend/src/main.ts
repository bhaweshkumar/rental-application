import { createApp } from 'vue'
import { createPinia } from 'pinia'
import PrimeVue from 'primevue/config'

import './assets/tokens.css'
import './assets/base.css'
import App from './App.vue'
import router from './router'
import { registerEvaluationTab } from './evaluationTabs'
import { RentalPreset } from './theme'

registerEvaluationTab({ key: 'sensitivity', label: 'Sensitivity', routeName: 'deal-sensitivity', strategies: ['ltr'] })
registerEvaluationTab({ key: 'attachments', label: 'Attachments', routeName: 'deal-attachments' })
registerEvaluationTab({ key: 'inspection', label: 'Inspection', routeName: 'deal-inspection' })
registerEvaluationTab({ key: 'scenarios', label: 'Scenarios', routeName: 'deal-scenarios', strategies: ['ltr'] })

const app = createApp(App)

app.use(createPinia())
app.use(router)
// Dark mode is disabled: 'none' matches no element, so dark tokens never apply.
app.use(PrimeVue, { theme: { preset: RentalPreset, options: { darkModeSelector: 'none' } } })

app.mount('#app')
