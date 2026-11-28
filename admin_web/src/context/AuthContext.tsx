import type { ReactNode } from 'react'
import { createContext, useContext, useMemo, useState } from 'react'

import { clearSession, getStoredSession, saveSession, type AuthSession } from '../lib/auth'
import type { AuthUser } from '../types/api'

interface AuthContextValue {
  session: AuthSession | null
  user: AuthUser | null
  login: (nextSession: AuthSession) => void
  logout: () => void
  updateUser: (user: AuthUser) => void
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<AuthSession | null>(() => getStoredSession())

  const value = useMemo<AuthContextValue>(
    () => ({
      session,
      user: session?.user ?? null,
      login: (nextSession) => {
        saveSession(nextSession)
        setSession(nextSession)
      },
      logout: () => {
        clearSession()
        setSession(null)
      },
      updateUser: (user) => {
        if (!session) {
          return
        }
        const nextSession = { ...session, user }
        saveSession(nextSession)
        setSession(nextSession)
      },
    }),
    [session],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext)
  if (!context) {
    throw new Error('useAuth must be used within AuthProvider')
  }
  return context
}
