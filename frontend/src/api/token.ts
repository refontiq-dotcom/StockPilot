/**
 * Persistance de la session (token JWT + utilisateur courant).
 *
 * Module volontairement sans dépendance (pas d'import Pinia/Vue) pour éviter
 * les cycles d'import entre le client HTTP et les stores : le client HTTP et
 * le store d'authentification passent tous deux par ce module.
 */

import type { UserPublic } from '../types/api'

const TOKEN_KEY = 'stockpilot.token'
const USER_KEY = 'stockpilot.user'

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

export function getStoredUser(): UserPublic | null {
  try {
    const raw = localStorage.getItem(USER_KEY)
    return raw ? (JSON.parse(raw) as UserPublic) : null
  } catch {
    return null
  }
}

export function setSession(token: string, user: UserPublic): void {
  localStorage.setItem(TOKEN_KEY, token)
  localStorage.setItem(USER_KEY, JSON.stringify(user))
}

export function clearSession(): void {
  localStorage.removeItem(TOKEN_KEY)
  localStorage.removeItem(USER_KEY)
}
