import {
  Activity,
  BookCopy,
  Boxes,
  FileText,
  Gauge,
  History,
  Newspaper,
  ScanSearch,
  Users,
  Wallet,
} from 'lucide-react'
import { NavLink } from 'react-router-dom'

export const navItems = [
  { to: '/', label: 'Dashboard', icon: Gauge },
  { to: '/sources', label: 'Sources', icon: Boxes },
  { to: '/raw', label: 'Raw articles', icon: Newspaper },
  { to: '/review', label: 'Review queue', icon: FileText },
  { to: '/categories', label: 'Categories', icon: BookCopy },
  { to: '/users', label: 'Users', icon: Users },
  { to: '/audit', label: 'Audit log', icon: History },
  { to: '/budget', label: 'LLM / Budget', icon: Wallet },
  { to: '/crawl', label: 'Crawl history', icon: ScanSearch },
]

export function Sidebar() {
  return (
    <aside className="hidden w-72 shrink-0 border-r border-slate-200 bg-slate-950 px-5 py-6 text-slate-100 lg:block">
      <div className="mb-8 flex items-center gap-3">
        <div className="rounded-xl bg-blue-500/20 p-2 text-blue-300">
          <Activity className="h-5 w-5" />
        </div>
        <div>
          <p className="text-sm text-slate-400">NguoiViet.sk</p>
          <h1 className="text-lg font-semibold">Admin newsroom</h1>
        </div>
      </div>
      <nav className="space-y-1">
        {navItems.map(({ to, label, icon: Icon }) => (
          <NavLink
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-xl px-3 py-2 text-sm font-medium transition ${
                isActive ? 'bg-slate-800 text-white' : 'text-slate-300 hover:bg-slate-900 hover:text-white'
              }`
            }
            key={to}
            to={to}
          >
            <Icon className="h-4 w-4" />
            {label}
          </NavLink>
        ))}
      </nav>
    </aside>
  )
}

/** Mobile/tablet navigation: the sidebar is hidden below lg, so without this there was no menu on a phone. */
export function MobileNav() {
  return (
    <nav className="flex gap-1 overflow-x-auto border-b border-slate-200 bg-slate-950 px-2 py-2 lg:hidden">
      {navItems.map(({ to, label, icon: Icon }) => (
        <NavLink
          className={({ isActive }) =>
            `flex shrink-0 items-center gap-1.5 rounded-lg px-3 py-2 text-sm font-medium ${
              isActive ? 'bg-slate-800 text-white' : 'text-slate-300'
            }`
          }
          end={to === '/'}
          key={to}
          to={to}
        >
          <Icon className="h-4 w-4" />
          {label}
        </NavLink>
      ))}
    </nav>
  )
}
