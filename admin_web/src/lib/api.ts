import axios, { AxiosHeaders, type AxiosRequestConfig } from 'axios'

import { clearSession, getStoredSession, saveSession } from './auth'
import type { ApiResponse, AuthTokens } from '../types/api'
import { buildSession } from './auth'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

export function resolveApiUrl(path: string): string {
  return path.startsWith('http://') || path.startsWith('https://') ? path : `${API_BASE_URL}${path}`
}

type RetriableConfig = AxiosRequestConfig & {
  _retry?: boolean
}

export const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
})

export function unwrapApiData<T>(response: ApiResponse<T>): T {
  if (!response.success || response.data === undefined || response.data === null) {
    throw new Error(response.message || 'API request failed')
  }
  return response.data
}

export function getApiErrorMessage(error: unknown, fallback = 'API request failed'): string {
  if (axios.isAxiosError<ApiResponse<unknown>>(error)) {
    return error.response?.data?.message ?? error.message ?? fallback
  }
  if (error instanceof Error) {
    return error.message
  }
  return fallback
}

let refreshPromise: Promise<string | null> | null = null

api.interceptors.request.use((config) => {
  const session = getStoredSession()
  const headers = AxiosHeaders.from((config.headers ?? {}) as Record<string, string>)
  if (session?.accessToken && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${session.accessToken}`)
    config.headers = headers
  }
  return config
})

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const status = error.response?.status as number | undefined
    const config = error.config as RetriableConfig | undefined
    const isAuthRoute = Boolean(
      config?.url?.includes('/admin/auth/login') || config?.url?.includes('/admin/auth/refresh'),
    )

    if (status !== 401 || !config || config._retry || isAuthRoute) {
      return Promise.reject(error)
    }

    config._retry = true
    const nextAccessToken = await refreshAccessToken()
    if (!nextAccessToken) {
      clearSession()
      if (window.location.pathname !== '/login') {
        window.location.href = '/login'
      }
      return Promise.reject(error)
    }

    const headers = AxiosHeaders.from((config.headers ?? {}) as Record<string, string>)
    headers.set('Authorization', `Bearer ${nextAccessToken}`)
    config.headers = headers
    return api(config)
  },
)

async function refreshAccessToken(): Promise<string | null> {
  if (refreshPromise) {
    return refreshPromise
  }

  const session = getStoredSession()
  if (!session?.refreshToken) {
    return null
  }

  refreshPromise = axios
    .post<ApiResponse<AuthTokens>>(`${API_BASE_URL}/admin/auth/refresh`, {
      refresh_token: session.refreshToken,
    })
    .then((response) => {
      const nextSession = buildSession(response.data.data)
      saveSession(nextSession)
      return nextSession.accessToken
    })
    .catch(() => {
      clearSession()
      return null
    })
    .finally(() => {
      refreshPromise = null
    })

  return refreshPromise
}
