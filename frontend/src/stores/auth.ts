/**
 * Store d'authentification (Pinia) : session courante + login/inscription.
 * Le token est persisté dans le localStorage via `api/token.ts`.
 */

import { defineStore } from 'pinia'
import { apiErrorOf, http } from '../api/http'
import { clearSession, getStoredUser, setSession } from '../api/token'
import type { LoginInput, RegisterInput, UserPublic } from '../types/api'

interface AuthState {
  user: UserPublic | null
  loading: boolean
  error: string | null
}

export const useAuthStore = defineStore('auth', {
  state: (): AuthState => ({
    user: getStoredUser(),
    loading: false,
    error: null,
  }),
  getters: {
    isAuthenticated: (state) => state.user !== null,
  },
  actions: {
    async login(input: LoginInput) {
      this.loading = true
      this.error = null
      try {
        const { data } = await http.post('/auth/login', input)
        setSession(data.token, data.user)
        this.user = data.user
      } catch (error) {
        this.error = apiErrorOf(error).detail
        throw error
      } finally {
        this.loading = false
      }
    },

    async register(input: RegisterInput) {
      this.loading = true
      this.error = null
      try {
        const { data } = await http.post('/auth/register', input)
        setSession(data.token, data.user)
        this.user = data.user
      } catch (error) {
        this.error = apiErrorOf(error).detail
        throw error
      } finally {
        this.loading = false
      }
    },

    logout() {
      clearSession()
      this.user = null
      this.error = null
    },
  },
})
