import { useQuery } from '@tanstack/react-query'

import { Badge } from '../../components/ui/Badge'
import { Spinner } from '../../components/ui/Spinner'
import { api } from '../../lib/api'
import { formatDateTime } from '../../lib/format'
import type { ApiResponse, AuditLog } from '../../types/api'

interface ArticleHistoryDrawerProps {
  articleId: string
  open: boolean
  onClose: () => void
}

export function ArticleHistoryDrawer({ articleId, open, onClose }: ArticleHistoryDrawerProps) {
  const historyQuery = useQuery({
    queryKey: ['article-history', articleId],
    queryFn: async () => {
      const response = await api.get<ApiResponse<AuditLog[]>>('/admin/audit', {
        params: { page: 1, size: 50, processed_article_id: articleId },
      })
      return response.data.data
    },
    enabled: open,
  })

  if (!open) {
    return null
  }

  return (
    <div className="fixed inset-y-0 right-0 z-40 w-full max-w-lg border-l border-slate-200 bg-white shadow-2xl">
      <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4">
        <div>
          <h3 className="text-lg font-semibold text-slate-950">Article history</h3>
          <p className="text-sm text-slate-500">Audit trail for the selected processed article.</p>
        </div>
        <button className="text-sm text-slate-500 hover:text-slate-900" onClick={onClose} type="button">
          Close
        </button>
      </div>
      <div className="h-full overflow-y-auto p-6">
        {historyQuery.isLoading ? (
          <Spinner />
        ) : (
          <div className="space-y-4">
            {(historyQuery.data ?? []).map((row) => (
              <div className="rounded-2xl border border-slate-200 p-4" key={row.id}>
                <div className="flex items-center justify-between gap-3">
                  <Badge tone="info">{row.action}</Badge>
                  <p className="text-xs text-slate-500">{formatDateTime(row.created_at)}</p>
                </div>
                <p className="mt-3 text-sm text-slate-700">{row.actor_email ?? 'system'}</p>
                <pre className="mt-3 overflow-x-auto rounded-xl bg-slate-50 p-3 text-xs text-slate-600">
                  {JSON.stringify(row.metadata, null, 2)}
                </pre>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
