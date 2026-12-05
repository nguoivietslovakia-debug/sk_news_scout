import { LogOut } from 'lucide-react'
import { Outlet, useNavigate } from 'react-router-dom'

import { useAuth } from '../../context/AuthContext'
import { MobileNav, Sidebar } from './Sidebar'

export function AdminLayout() {
  const navigate = useNavigate()
  const { user, logout } = useAuth()

  const handleLogout = () => {
    logout()
    navigate('/login')
  }

  return (
    <div className="flex min-h-screen bg-canvas">
      <Sidebar />
      <div className="flex min-h-screen min-w-0 flex-1 flex-col overflow-x-hidden">
        <MobileNav />
        <header className="border-b border-slate-200 bg-white px-3 py-3 shadow-sm sm:px-6 sm:py-4">
          <div className="flex items-center justify-between gap-4">
            <div className="min-w-0">
              <p className="hidden text-sm text-slate-500 sm:block">Standalone admin dashboard</p>
              <h2 className="truncate text-base font-semibold text-slate-900 sm:text-xl">SK Scout control panel</h2>
            </div>
            <div className="flex items-center gap-2 sm:gap-4">
              <div className="hidden text-right sm:block">
                <p className="text-sm font-medium text-slate-900">{user?.email}</p>
                <p className="text-xs uppercase tracking-wide text-slate-500">{user?.role}</p>
              </div>
              <button
                className="inline-flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-2 text-sm font-medium text-slate-700 transition hover:bg-slate-50"
                onClick={handleLogout}
                type="button"
              >
                <LogOut className="h-4 w-4" />
                Logout
              </button>
            </div>
          </div>
        </header>
        <main className="min-w-0 flex-1 p-3 sm:p-6">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
