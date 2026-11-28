import { useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { ArrowLeft, ExternalLink, X } from 'lucide-react'

import { Badge } from '../../components/ui/Badge'
import { Button } from '../../components/ui/Button'
import { Pagination } from '../../components/ui/Pagination'
import { Spinner } from '../../components/ui/Spinner'
import { Table } from '../../components/ui/Table'
import { api, resolveApiUrl } from '../../lib/api'
import { formatDateTime, formatNumber } from '../../lib/format'
import type { ApiResponse, CrawlRun, RawArticle } from '../../types/api'

const STATUS_TONE: Record<string, 'success' | 'danger' | 'warning'> = {
  success: 'success',
  failed: 'danger',
  running: 'warning',
}

function routingTone(decision: string | null): 'success' | 'danger' | 'warning' | 'neutral' {
  if (decision === 'generate_draft') return 'success'
  if (decision === 'reject') return 'danger'
  if (decision === 'archive' || decision === 'human_review') return 'warning'
  return 'neutral'
}

export function RawArticlesRunPage() {
  const { crawlRunId } = useParams<{ crawlRunId: string }>()
  const navigate = useNavigate()
  const [page, setPage] = useState(1)
  const [selectedArticle, setSelectedArticle] = useState<RawArticle | null>(null)

  const runQuery = useQuery({
    queryKey: ['crawl-run', crawlRunId],
    queryFn: async () => {
      const response = await api.get<ApiResponse<CrawlRun[]>>('/admin/crawl/runs', {
        params: { page: 1, size: 100 },
      })
      return response.data.data.find((r) => r.id === crawlRunId) ?? null
    },
    enabled: Boolean(crawlRunId),
  })

  const articlesQuery = useQuery({
    queryKey: ['raw-articles-run', crawlRunId, page],
    queryFn: async () => {
      const response = await api.get<ApiResponse<RawArticle[]>>('/admin/raw-articles', {
        params: { crawl_run_id: crawlRunId, page, size: 20 },
      })
      return response.data
    },
    enabled: Boolean(crawlRunId),
  })

  const run = runQuery.data

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start gap-3">
        <Button variant="ghost" onClick={() => navigate('/raw')}>
          <ArrowLeft className="mr-1 h-4 w-4" />
          Raw articles
        </Button>
        <div className="flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-3xl font-semibold text-slate-950">
              Run {run ? formatDateTime(run.started_at) : '…'}
            </h1>
            {run && (
              <Badge tone={STATUS_TONE[run.status] ?? 'neutral'}>{run.status}</Badge>
            )}
          </div>
          {run && (
            <p className="mt-1 text-sm text-slate-500">
              Triggered by {run.triggered_by} · Finished {formatDateTime(run.finished_at)}
            </p>
          )}
        </div>
      </div>

      {articlesQuery.isLoading ? (
        <Spinner />
      ) : (
        <Table>
          <thead className="bg-slate-50">
            <tr className="text-left text-xs uppercase tracking-wide text-slate-500">
              <th className="px-4 py-3">Title</th>
              <th className="px-4 py-3">Source</th>
              <th className="px-4 py-3">Routing</th>
              <th className="px-4 py-3">Score</th>
              <th className="px-4 py-3">Language</th>
              <th className="px-4 py-3">Published</th>
              <th className="px-4 py-3">Fetched</th>
              <th className="px-4 py-3" />
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 text-sm">
            {(articlesQuery.data?.data ?? []).map((article) => (
              <tr
                key={article.id}
                className="cursor-pointer hover:bg-slate-50"
                onClick={() => setSelectedArticle(article)}
              >
                <td className="max-w-xs px-4 py-3">
                  <span className="line-clamp-2 text-slate-800">{article.title_original}</span>
                </td>
                <td className="px-4 py-3 text-slate-600">{article.source_name}</td>
                <td className="px-4 py-3">
                  <Badge tone={routingTone(article.routing_decision)}>{article.routing_decision ?? 'unrouted'}</Badge>
                </td>
                <td className="px-4 py-3">{formatNumber(article.routing_score)}</td>
                <td className="px-4 py-3">
                  <Badge>{article.language.toUpperCase()}</Badge>
                </td>
                <td className="px-4 py-3">{formatDateTime(article.published_at)}</td>
                <td className="px-4 py-3">{formatDateTime(article.fetched_at)}</td>
                <td className="px-4 py-3">
                  <a
                    className="inline-flex items-center gap-1 text-blue-600 hover:underline"
                    href={article.original_url}
                    rel="noopener noreferrer"
                    target="_blank"
                    onClick={(e) => e.stopPropagation()}
                  >
                    <ExternalLink className="h-3 w-3" />
                    Open
                  </a>
                </td>
              </tr>
            ))}
          </tbody>
        </Table>
      )}

      <Pagination
        page={page}
        size={20}
        total={articlesQuery.data?.meta?.total}
        onPageChange={setPage}
      />

      {selectedArticle && (
        <div className="fixed inset-0 z-40 flex justify-end" onClick={() => setSelectedArticle(null)}>
          <div
            className="relative z-50 flex h-full w-full max-w-lg flex-col overflow-y-auto bg-white shadow-xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4">
              <h2 className="text-base font-semibold text-slate-900">Raw article</h2>
              <button
                className="rounded-lg p-1 text-slate-500 hover:bg-slate-100"
                onClick={() => setSelectedArticle(null)}
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="flex-1 space-y-4 px-6 py-5 text-sm">
              <div>
                <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-400">Title</p>
                <p className="text-slate-800">{selectedArticle.title_original}</p>
              </div>
              <div className="flex gap-6">
                <div>
                  <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-400">Language</p>
                  <Badge>{selectedArticle.language.toUpperCase()}</Badge>
                </div>
                <div>
                  <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-400">Source</p>
                  <p className="text-slate-700">{selectedArticle.source_name}</p>
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div className="rounded-xl bg-slate-50 px-3 py-2">
                  <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-400">Routing decision</p>
                  <Badge tone={routingTone(selectedArticle.routing_decision)}>
                    {selectedArticle.routing_decision ?? 'unrouted'}
                  </Badge>
                </div>
                <div className="rounded-xl bg-slate-50 px-3 py-2">
                  <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-400">Routing score</p>
                  <p className="text-slate-700">{formatNumber(selectedArticle.routing_score)}</p>
                </div>
              </div>
              {selectedArticle.rewrite_failure_reason ? (
                <div className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2">
                  <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-rose-400">Rewrite failure</p>
                  <p className="text-rose-700">{selectedArticle.rewrite_failure_reason}</p>
                </div>
              ) : null}
              {selectedArticle.routing_score_payload ? (
                <div>
                  <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">Routing score payload</p>
                  <div className="grid grid-cols-2 gap-2">
                    {Object.entries(selectedArticle.routing_score_payload).map(([key, value]) => (
                      <div className="rounded-lg bg-slate-50 px-3 py-2" key={key}>
                        <p className="text-xs uppercase tracking-wide text-slate-400">{key}</p>
                        <p className="font-semibold text-slate-800">{formatNumber(value)}</p>
                      </div>
                    ))}
                  </div>
                </div>
              ) : null}
              <div className="flex gap-6">
                <div>
                  <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-400">Fetched at</p>
                  <p className="text-slate-700">{formatDateTime(selectedArticle.fetched_at)}</p>
                </div>
                <div>
                  <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-400">Published at</p>
                  <p className="text-slate-700">{formatDateTime(selectedArticle.published_at)}</p>
                </div>
              </div>
              <div>
                <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-400">Source URL</p>
                <a
                  className="break-all text-blue-600 hover:underline"
                  href={selectedArticle.original_url}
                  rel="noopener noreferrer"
                  target="_blank"
                >
                  {selectedArticle.original_url}
                </a>
              </div>
              <div>
                <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">Source categories</p>
                <div className="flex flex-wrap gap-2">
                  {selectedArticle.source_categories.map((value) => <Badge key={value}>{value}</Badge>)}
                  {selectedArticle.source_categories.length === 0 ? <span className="text-slate-400">None</span> : null}
                </div>
              </div>
              <div>
                <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">Source tags</p>
                <div className="flex flex-wrap gap-2">
                  {selectedArticle.source_tags.map((value) => <Badge key={value}>{value}</Badge>)}
                  {selectedArticle.source_tags.length === 0 ? <span className="text-slate-400">None</span> : null}
                </div>
              </div>
              <div>
                <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">Verified source images</p>
                <div className="grid grid-cols-2 gap-3">
                  {selectedArticle.source_images.map((image) => (
                    <a href={image.original_url} key={image.id} rel="noopener noreferrer" target="_blank">
                      <img alt={image.alt_text || selectedArticle.title_original} className="h-28 w-full rounded-lg object-cover" src={resolveApiUrl(image.public_url)} />
                      <p className="mt-1 text-xs text-slate-500">{image.is_cover ? 'Cover · ' : ''}{image.width}×{image.height}</p>
                    </a>
                  ))}
                </div>
                {selectedArticle.source_images.length === 0 ? <p className="text-slate-400">No valid images.</p> : null}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
