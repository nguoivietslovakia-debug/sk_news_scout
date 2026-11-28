import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'

import { Badge } from '../../components/ui/Badge'
import { Input } from '../../components/ui/Input'
import { Pagination } from '../../components/ui/Pagination'
import { Spinner } from '../../components/ui/Spinner'
import { Table } from '../../components/ui/Table'
import { api } from '../../lib/api'
import { formatDateTime } from '../../lib/format'
import type { ApiResponse, AuditLog } from '../../types/api'

export function AuditLogPage() {
  const [page, setPage] = useState(1)
  const [action, setAction] = useState('')
  const [actorEmail, setActorEmail] = useState('')

  const auditQuery = useQuery({
    queryKey: ['audit-logs', page, action, actorEmail],
    queryFn: async () => {
      const response = await api.get<ApiResponse<AuditLog[]>>('/admin/audit', {
        params: {
          page,
          size: 20,
          action: action || undefined,
          actor_email: actorEmail || undefined,
        },
      })
      return response.data
    },
  })

  if (auditQuery.isLoading) {
    return <Spinner />
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-semibold text-slate-950">Audit log</h1>
        <p className="mt-1 text-sm text-slate-500">Review operator activity and system actions across the newsroom.</p>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Input label="Action" onChange={(event) => setAction(event.target.value)} placeholder="article_updated" value={action} />
        <Input
          label="Actor email"
          onChange={(event) => setActorEmail(event.target.value)}
          placeholder="admin@example.com"
          value={actorEmail}
        />
      </div>

      <Table>
        <thead className="bg-slate-50">
          <tr className="text-left text-xs uppercase tracking-wide text-slate-500">
            <th className="px-4 py-3">When</th>
            <th className="px-4 py-3">Actor</th>
            <th className="px-4 py-3">Action</th>
            <th className="px-4 py-3">Metadata</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100 text-sm">
          {(auditQuery.data?.data ?? []).map((row) => (
            <tr key={row.id}>
              <td className="px-4 py-3">{formatDateTime(row.created_at)}</td>
              <td className="px-4 py-3">{row.actor_email ?? 'system'}</td>
              <td className="px-4 py-3">
                <Badge tone="info">{row.action}</Badge>
              </td>
              <td className="px-4 py-3">
                <pre className="max-w-xl overflow-x-auto rounded-xl bg-slate-50 p-3 text-xs text-slate-600">
                  {JSON.stringify(row.metadata, null, 2)}
                </pre>
              </td>
            </tr>
          ))}
        </tbody>
      </Table>

      <Pagination page={page} size={20} total={auditQuery.data?.meta?.total} onPageChange={setPage} />
    </div>
  )
}
