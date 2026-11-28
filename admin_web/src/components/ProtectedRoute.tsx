import { useQuery } from '@tanstack/react-query'
import { useEffect } from 'react'
import { Navigate, Outlet } from 'react-router-dom'

import { useAuth } from '../context/AuthContext'
import { api, unwrapApiData } from '../lib/api'
import { Spinner } from './ui/Spinner'
import type { ApiResponse, AuthUser } from '../types/api'

export function ProtectedRoute() {
  const { session, logout, updateUser } = useAuth()
  const accessToken = session?.accessToken

  const meQuery = useQuery({
    queryKey: ['auth', 'me', accessToken],
    queryFn: async () => {
      const response = await api.get<ApiResponse<AuthUser>>('/admin/auth/me')
      return unwrapApiData(response.data)
    },
    enabled: Boolean(accessToken),
    retry: false,
  })

  useEffect(() => {
    if (!session || !meQuery.data) {
      return
    }
    if (
      session.user.id !== meQuery.data.id ||
      session.user.role !== meQuery.data.role ||
      session.user.email !== meQuery.data.email
    ) {
      updateUser(meQuery.data)
    }
  }, [meQuery.data, session, updateUser])

  useEffect(() => {
    const request_finished = meQuery.isFetched && !meQuery.isFetching
    if (session && request_finished && (meQuery.isError || !meQuery.data)) {
      logout()
    }
  }, [logout, meQuery.data, meQuery.isError, meQuery.isFetched, meQuery.isFetching, session])

  if (!session) {
    return <Navigate replace to="/login" />
  }

  if (meQuery.isLoading || meQuery.isFetching) {
    return <Spinner />
  }

  if (meQuery.isError || !meQuery.data) {
    return <Navigate replace to="/login" />
  }

  return <Outlet />
}
