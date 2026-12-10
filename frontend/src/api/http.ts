/**
 * Client HTTP unique de l'application.
 *
 * - `baseURL: '/api'` : le front appelle l'API en relative ; en dev le proxy
 *   Vite renvoie vers le back-end (:8000), en prod nginx fait le même travail.
 * - Injection du JWT (Bearer) sur chaque requête.
 * - Sur 401 (hors login/register) : session invalidée → retour à /login.
 * - Erreurs uniformes du back-end : `{ detail, code }`.
 */

import axios, { AxiosError } from 'axios'
import { clearSession, getToken } from './token'

export const http = axios.create({ baseURL: '/api' })

http.interceptors.request.use((config) => {
  const token = getToken()
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

http.interceptors.response.use(
  (response) => response,
  (error: AxiosError) => {
    const isAuthRoute = /\/auth\/(login|register)$/.test(error.config?.url ?? '')
    if (error.response?.status === 401 && !isAuthRoute) {
      clearSession()
      // Rechargement simple : le guard du routeur redirigera vers /login.
      window.location.href = '/login'
    }
    return Promise.reject(error)
  },
)

/** Normalise une erreur Axios en `{ detail, code? }` lisible par l'UI. */
export function apiErrorOf(error: unknown): { detail: string; code?: string } {
  const data = (error as AxiosError<{ detail?: unknown; code?: string }>)?.response?.data
  const detail = data?.detail
  if (typeof detail === 'string') return { detail, code: data?.code }
  if (Array.isArray(detail) && typeof detail[0]?.msg === 'string') {
    return { detail: detail[0].msg }
  }
  return { detail: 'Une erreur est survenue.', code: data?.code }
}
