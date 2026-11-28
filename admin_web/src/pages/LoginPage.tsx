import type { FormEvent } from 'react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'

import { useAuth } from '../context/AuthContext'
import { buildSession } from '../lib/auth'
import { api } from '../lib/api'
import { Button } from '../components/ui/Button'
import { Input } from '../components/ui/Input'
import type { ApiResponse, AuthTokens } from '../types/api'

export function LoginPage() {
  const navigate = useNavigate()
  const { login } = useAuth()
  const [error, setError] = useState<string | null>(null)
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)

  const onSubmit = async (event?: FormEvent<HTMLFormElement>) => {
    event?.preventDefault()
    setError(null)
    const normalizedEmail = email.trim().toLowerCase()
    if (!normalizedEmail || !normalizedEmail.includes('@')) {
      setError('Please enter a valid email address')
      return
    }
    if (!password) {
      setError('Please enter your password')
      return
    }

    setIsSubmitting(true)
    try {
      const response = await api.post<ApiResponse<AuthTokens>>('/admin/auth/login', {
        email: normalizedEmail,
        password,
      })
      login(buildSession(response.data.data))
      navigate('/')
    } catch (submitError) {
      setError('Invalid email or password')
      console.error(submitError)
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-950 px-4">
      <div className="relative z-10 w-full max-w-md rounded-3xl bg-white p-8 shadow-2xl">
        <div className="mb-8">
          <p className="text-sm uppercase tracking-[0.2em] text-brand">NguoiViet.sk</p>
          <h1 className="mt-2 text-3xl font-semibold text-slate-950">Admin login</h1>
          <p className="mt-2 text-sm text-slate-500">Manage sources, drafts, publishing, and crawl operations.</p>
        </div>
        <form className="space-y-4" noValidate onSubmit={onSubmit}>
          <Input
            autoComplete="email"
            label="Email"
            onChange={(event) => setEmail(event.target.value)}
            placeholder="admin@example.com"
            type="email"
            value={email}
          />
          <Input
            autoComplete="current-password"
            label="Password"
            onChange={(event) => setPassword(event.target.value)}
            placeholder="Your password"
            type="password"
            value={password}
          />
          {error ? <p className="rounded-xl bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</p> : null}
          <Button className="pointer-events-auto relative z-10 w-full" disabled={isSubmitting} onClick={() => void onSubmit()} type="button">
            {isSubmitting ? 'Signing in...' : 'Sign in'}
          </Button>
        </form>
      </div>
    </div>
  )
}
