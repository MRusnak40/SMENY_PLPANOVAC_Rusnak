import { demoApi } from './demo'
import { createHttpClient } from './http'
import { createApi } from './http-api'
// zde vyberu skutecny HTTP adapter nebo ukazku; ostatni obrazovky pouzivaji stejne rozhrani.
const source = import.meta.env.VITE_DATA_SOURCE || 'api'
if (!['demo', 'api'].includes(source))
  throw new Error('VITE_DATA_SOURCE must be demo or api.')
export const isDemo = source === 'demo'
const baseUrl = (import.meta.env.VITE_API_BASE_URL || '/api').replace(
  /\/$/,
  '',
)

const request = createHttpClient(baseUrl)
const httpApi = createApi(request)
// rezim api pri chybe site nebo serveru sam neprepina na umele udaje.
export const api = isDemo ? demoApi : httpApi
