import type { AuthTokens } from '../types/api'

const STORAGE_KEY = 'sk-scout-admin-session'

export interface AuthSession {
  accessToken: string
  refreshToken: string
  expiresIn: number
  user: AuthTokens['user']
}

export function buildSession(tokens: AuthTokens): AuthSession {
  return {
    accessToken: tokens.access_token,
    refreshToken: tokens.refresh_token,
    expiresIn: tokens.expires_in,
    user: tokens.user,
  }
}

export function getStoredSession(): AuthSession | null {
  const raw = window.localStorage.getItem(STORAGE_KEY)
  if (!raw) {
    return null
  }
  try {
    return JSON.parse(raw) as AuthSession
  } catch {
    window.localStorage.removeItem(STORAGE_KEY)
    return null
  }
}

export function saveSession(session: AuthSession): void {
  window.localStorage.setItem(STORAGE_KEY, JSON.stringify(session))
}

export function clearSession(): void {
  window.localStorage.removeItem(STORAGE_KEY)
}
