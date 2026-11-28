import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { ChevronRight, Newspaper } from 'lucide-react'

import { Badge } from '../../components/ui/Badge'
import { Button } from '../../components/ui/Button'
import { Spinner } from '../../components/ui/Spinner'
import { api } from '../../lib/api'
import { formatDateTime } from '../../lib/format'
import type { ApiResponse, Source, SourceRawArticleGroups } from '../../types/api'

const STATUS_TONE = {
  success: 'success',
  failed: 'danger',
  running: 'warning',
} as const

function statusTone(status: string | null): 'success' | 'danger' | 'warning' | 'neutral' {
  if (!status) return 'neutral'
  return (STATUS_TONE as Record<string, 'success' | 'danger' | 'warning'>)[status] ?? 'neutral'
}

function routingTone(decision: string | null): 'success' | 'danger' | 'warning' | 'neutral' {
  if (decision === 'generate_draft') return 'success'
  if (decision === 'reject') return 'danger'
  if (decision === 'archive' || decision === 'human_review') return 'warning'
  return 'neutral'
}

export function RawArticlesPage() {
  const navigate = useNavigate()
  const [sourceId, setSourceId] = useState<string>('')

  const sourcesQuery = useQuery({
    queryKey: ['sources-all'],
    queryFn: async () => {
      const response = await api.get<ApiResponse<Source[]>>('/admin/sources', { params: { page: 1, size: 100 } })
      return response.data.data
    },
  })

  const groupedQuery = useQuery({
    queryKey: ['raw-articles-grouped', sourceId],
    queryFn: async () => {
      const response = await api.get<ApiResponse<SourceRawArticleGroups[]>>('/admin/raw-articles/grouped', {
        params: { source_id: sourceId || undefined, runs: 10 },
      })
      return response.data.data
    },
  })

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-semibold text-slate-950">Raw articles</h1>
        <p className="mt-1 text-sm text-slate-500">Crawled source content grouped by source and crawl run.</p>
      </div>

      <div className="flex items-center gap-3">
        <label className="text-sm font-medium text-slate-700">Filter by source</label>
        <select
          className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm outline-none focus:border-blue-500"
          value={sourceId}
          onChange={(e) => setSourceId(e.target.value)}
        >
          <option value="">All sources</option>
          {(sourcesQuery.data ?? []).map((s) => (
            <option key={s.id} value={s.id}>
              {s.name}
            </option>
          ))}
        </select>
      </div>

      {groupedQuery.isLoading ? (
        <Spinner />
      ) : (
        <div className="space-y-8">
          {(groupedQuery.data ?? []).map((sourceGroup) => (
            <section key={sourceGroup.source_id} className="rounded-2xl border border-slate-200 bg-white">
              <div className="flex items-center gap-3 border-b border-slate-100 px-5 py-4">
                <Newspaper className="h-5 w-5 text-slate-400" />
                <h2 className="text-base font-semibold text-slate-900">{sourceGroup.source_name}</h2>
                <span className="text-sm text-slate-400">{sourceGroup.groups.length} run(s)</span>
              </div>

              <div className="divide-y divide-slate-100">
                {sourceGroup.groups.map((group, idx) => (
                  <div key={group.crawl_run_id ?? `no-run-${idx}`} className="px-5 py-4">
                    <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-medium text-slate-700">
                          {group.started_at ? formatDateTime(group.started_at) : 'Unknown run'}
                        </span>
                        {group.status && (
                          <Badge tone={statusTone(group.status)}>{group.status}</Badge>
                        )}
                        <span className="text-xs text-slate-400">{group.total_count} article(s)</span>
                      </div>
                      {group.crawl_run_id && group.total_count > 3 && (
                        <Button
                          variant="ghost"
                          onClick={() => navigate(`/raw/run/${group.crawl_run_id}`)}
                        >
                          Show more ({group.total_count - group.articles.length} more)
                          <ChevronRight className="ml-1 h-4 w-4" />
                        </Button>
                      )}
                    </div>

                    <ul className="space-y-2">
                      {group.articles.map((article) => (
                        <li
                          key={article.id}
                          className="flex items-start justify-between gap-3 rounded-lg bg-slate-50 px-3 py-2 text-sm"
                        >
                          <span className="min-w-0">
                            <span className="line-clamp-2 text-slate-700">{article.title_original}</span>
                            <span className="mt-2 flex flex-wrap gap-2">
                              <Badge tone={routingTone(article.routing_decision)}>{article.routing_decision ?? 'unrouted'}</Badge>
                              <Badge>score {article.routing_score ?? '—'}</Badge>
                            </span>
                          </span>
                          <a
                            className="shrink-0 text-blue-600 hover:underline"
                            href={article.original_url}
                            rel="noopener noreferrer"
                            target="_blank"
                          >
                            Source
                          </a>
                        </li>
                      ))}
                      {group.articles.length === 0 && (
                        <li className="text-sm text-slate-400">No articles in this run.</li>
                      )}
                    </ul>
                  </div>
                ))}
              </div>
            </section>
          ))}

          {(groupedQuery.data ?? []).length === 0 && !groupedQuery.isLoading && (
            <p className="text-sm text-slate-500">No raw articles found.</p>
          )}
        </div>
      )}
    </div>
  )
}
