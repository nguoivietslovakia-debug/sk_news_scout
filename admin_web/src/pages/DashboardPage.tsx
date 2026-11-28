import { useQueries, useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'

import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Spinner } from '../components/ui/Spinner'
import { Table } from '../components/ui/Table'
import { api } from '../lib/api'
import { formatCurrency, formatDateTime, formatNumber } from '../lib/format'
import type { ApiResponse, Article, BudgetSummary, CrawlRun } from '../types/api'

async function fetchArticleSnapshot(status?: string, size = 5) {
  const response = await api.get<ApiResponse<Article[]>>('/admin/articles', {
    params: { page: 1, size, status },
  })
  return response.data
}

export function DashboardPage() {
  const articleQueries = useQueries({
    queries: [
      { queryKey: ['dashboard', 'drafts'], queryFn: () => fetchArticleSnapshot('draft') },
      { queryKey: ['dashboard', 'approved'], queryFn: () => fetchArticleSnapshot('approved', 1) },
      { queryKey: ['dashboard', 'published'], queryFn: () => fetchArticleSnapshot('published', 1) },
    ],
  })

  const crawlRunsQuery = useQuery({
    queryKey: ['dashboard', 'crawl-runs'],
    queryFn: async () => {
      const response = await api.get<ApiResponse<CrawlRun[]>>('/admin/crawl/runs', { params: { page: 1, size: 5 } })
      return response.data
    },
  })

  const budgetSummaryQuery = useQuery({
    queryKey: ['dashboard', 'budget-summary'],
    queryFn: async () => {
      const response = await api.get<ApiResponse<BudgetSummary>>('/admin/budget/summary')
      return response.data.data
    },
  })

  const runCrawl = async () => {
    await api.post('/admin/crawl/run')
    await crawlRunsQuery.refetch()
  }

  if (articleQueries.some((query) => query.isLoading) || crawlRunsQuery.isLoading || budgetSummaryQuery.isLoading) {
    return <Spinner />
  }

  const draftSnapshot = articleQueries[0].data
  const approvedSnapshot = articleQueries[1].data
  const publishedSnapshot = articleQueries[2].data
  const crawlRuns = crawlRunsQuery.data?.data ?? []
  const budgetSummary = budgetSummaryQuery.data

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-semibold text-slate-950">Dashboard</h1>
          <p className="mt-1 text-sm text-slate-500">Editorial operations, crawl controls, and spend overview.</p>
        </div>
        <Button onClick={runCrawl}>Run crawl now</Button>
      </div>

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <MetricCard label="Drafts" value={draftSnapshot?.meta?.total ?? 0} />
        <MetricCard label="Approved" value={approvedSnapshot?.meta?.total ?? 0} />
        <MetricCard label="Published" value={publishedSnapshot?.meta?.total ?? 0} />
        <MetricCard label="Budget spent" value={budgetSummary ? formatCurrency(budgetSummary.spent_usd) : '—'} />
      </div>

      <div className="grid gap-6 xl:grid-cols-[1.6fr,1fr]">
        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-lg font-semibold text-slate-950">Latest review queue</h2>
              <p className="text-sm text-slate-500">Newest draft articles ready for editing and publishing.</p>
            </div>
            <Link className="text-sm font-medium text-brand" to="/review">
              Open queue
            </Link>
          </div>
          <Table>
            <thead className="bg-slate-50">
              <tr className="text-left text-xs uppercase tracking-wide text-slate-500">
                <th className="px-4 py-3">Title</th>
                <th className="px-4 py-3">Priority</th>
                <th className="px-4 py-3">Score</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-sm">
              {(draftSnapshot?.data ?? []).map((article) => (
                <tr key={article.id}>
                  <td className="px-4 py-3">
                    <Link className="font-medium text-slate-900 hover:text-brand" to={`/review/${article.id}`}>
                      {article.title}
                    </Link>
                    <p className="mt-1 text-xs text-slate-500">{formatDateTime(article.created_at)}</p>
                  </td>
                  <td className="px-4 py-3">
                    <Badge tone={article.priority === 'hot_news' ? 'danger' : article.priority === 'high' ? 'warning' : 'neutral'}>
                      {article.priority}
                    </Badge>
                  </td>
                  <td className="px-4 py-3">{formatNumber(article.scores.overall)}</td>
                </tr>
              ))}
            </tbody>
          </Table>
        </section>

        <div className="space-y-6">
          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-lg font-semibold text-slate-950">Monthly spend</h2>
            <p className="mt-1 text-sm text-slate-500">{budgetSummary?.month ?? '—'}</p>
            <div className="mt-4 h-3 rounded-full bg-slate-100">
              <div
                className="h-3 rounded-full bg-brand"
                style={{
                  width: `${budgetSummary ? Math.min((budgetSummary.spent_usd / budgetSummary.budget_limit_usd) * 100, 100) : 0}%`,
                }}
              />
            </div>
            <div className="mt-4 grid grid-cols-2 gap-3 text-sm">
              <InfoRow label="Budget" value={budgetSummary ? formatCurrency(budgetSummary.budget_limit_usd) : '—'} />
              <InfoRow label="Remaining" value={budgetSummary ? formatCurrency(budgetSummary.remaining_usd) : '—'} />
              <InfoRow label="Spent" value={budgetSummary ? formatCurrency(budgetSummary.spent_usd) : '—'} />
              <InfoRow label="Usage rows" value={budgetSummary ? formatNumber(budgetSummary.usage_count) : '—'} />
            </div>
          </section>

          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-lg font-semibold text-slate-950">Recent crawl runs</h2>
              <Link className="text-sm font-medium text-brand" to="/crawl">
                View all
              </Link>
            </div>
            <div className="space-y-3">
              {crawlRuns.map((run) => (
                <div className="rounded-xl border border-slate-100 px-4 py-3" key={run.id}>
                  <div className="flex items-center justify-between">
                    <p className="text-sm font-medium text-slate-900">{formatDateTime(run.started_at)}</p>
                    <Badge tone={run.status === 'success' ? 'success' : run.status === 'failed' ? 'danger' : 'warning'}>
                      {run.status}
                    </Badge>
                  </div>
                  <p className="mt-1 text-sm text-slate-500">
                    Triggered by {run.triggered_by} · candidates {formatNumber(run.stats.candidates)} · drafted{' '}
                    {formatNumber(run.stats.drafted)}
                  </p>
                </div>
              ))}
            </div>
          </section>
        </div>
      </div>
    </div>
  )
}

function MetricCard({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
      <p className="text-sm text-slate-500">{label}</p>
      <p className="mt-2 text-3xl font-semibold text-slate-950">{value}</p>
    </div>
  )
}

function InfoRow({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <p className="text-xs uppercase tracking-wide text-slate-400">{label}</p>
      <p className="mt-1 font-medium text-slate-900">{value}</p>
    </div>
  )
}
