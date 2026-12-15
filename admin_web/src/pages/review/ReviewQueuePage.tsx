import { useQuery } from '@tanstack/react-query'
import { ArrowDown, ArrowUp, ChevronsUpDown } from 'lucide-react'
import { Link, useLocation, useSearchParams } from 'react-router-dom'
import { useMemo, useState } from 'react'

import { Badge } from '../../components/ui/Badge'
import { Button } from '../../components/ui/Button'
import { Input } from '../../components/ui/Input'
import { Pagination } from '../../components/ui/Pagination'
import { Select } from '../../components/ui/Select'
import { Spinner } from '../../components/ui/Spinner'
import { Table } from '../../components/ui/Table'
import { api } from '../../lib/api'
import { formatDateTime, formatNumber } from '../../lib/format'
import type { ApiResponse, Article, Category } from '../../types/api'
import { TipModal } from './TipModal'

type SortKey = 'attention' | 'title' | 'status' | 'priority' | 'recommendation' | 'overall' | 'vietnam_relevance' | 'created_at'
type SortDirection = 'asc' | 'desc'

const STATUS_TONE: Record<string, 'success' | 'danger' | 'warning' | 'neutral'> = {
  approved: 'success',
  draft: 'warning',
  published: 'success',
  rejected: 'danger',
}

const RECOMMENDATION_TONE: Record<string, 'success' | 'warning' | 'neutral'> = {
  publish: 'success',
  review: 'warning',
}

export function ReviewQueuePage() {
  const [page, setPage] = useState(1)
  const [searchParams, setSearchParams] = useSearchParams()
  const location = useLocation()
  const notice = (location.state as { notice?: string } | null)?.notice
  const [status, setStatusState] = useState(searchParams.get('status') ?? '')
  const setStatus = (value: string) => {
    setStatusState(value)
    setPage(1)
    setSearchParams(value ? { status: value } : {}, { replace: true })
  }
  const [priority, setPriority] = useState('')
  const [category, setCategory] = useState('')
  const [search, setSearch] = useState('')
  const [sortKey, setSortKey] = useState<SortKey>('attention')
  const [sortDirection, setSortDirection] = useState<SortDirection>('desc')
  const [tipOpen, setTipOpen] = useState(false)

  const articlesQuery = useQuery({
    queryKey: ['review-queue', page, status, priority, category, search],
    queryFn: async () => {
      const response = await api.get<ApiResponse<Article[]>>('/admin/articles', {
        params: {
          page,
          size: 12,
          status: status || undefined,
          priority: priority || undefined,
          category: category || undefined,
          search: search || undefined,
        },
      })
      return response.data
    },
  })

  const categoriesQuery = useQuery({
    queryKey: ['review-queue', 'categories'],
    queryFn: async () => {
      const response = await api.get<ApiResponse<Category[]>>('/admin/categories', { params: { page: 1, size: 100, active: true } })
      return response.data.data
    },
  })

  const sortedArticles = useMemo(() => {
    const rows = [...(articlesQuery.data?.data ?? [])]
    rows.sort((left, right) => compareArticles(left, right, sortKey, sortDirection))
    return rows
  }, [articlesQuery.data?.data, sortDirection, sortKey])

  const updateSort = (nextKey: SortKey) => {
    if (nextKey === sortKey) {
      setSortDirection((current) => (current === 'asc' ? 'desc' : 'asc'))
      return
    }
    setSortKey(nextKey)
    setSortDirection(nextKey === 'created_at' ? 'desc' : 'asc')
  }

  if (articlesQuery.isLoading || categoriesQuery.isLoading) {
    return <Spinner />
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold text-slate-950">Review queue</h1>
          <p className="mt-1 text-sm text-slate-500">Review generated drafts, inspect scores, and open the editor.</p>
        </div>
        <Button onClick={() => setTipOpen(true)} type="button">
          + Add tip (link)
        </Button>
      </div>
      <TipModal categories={categoriesQuery.data ?? []} onClose={() => setTipOpen(false)} open={tipOpen} />
      {notice ? (
        <p className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2 text-sm text-emerald-800" role="status">
          ✓ {notice}
          {status === 'draft' ? ' – nižšie sú články, ktoré ešte čakajú na schválenie.' : ''}
        </p>
      ) : null}

      <div className="grid gap-4 md:grid-cols-4">
        <Select label="Status" onChange={(event) => setStatus(event.target.value)} value={status}>
          <option value="">All</option>
          <option value="draft">draft (čaká na schválenie)</option>
          <option value="approved">approved</option>
          <option value="rejected">rejected</option>
          <option value="published">published</option>
        </Select>
        <Select label="Priority" onChange={(event) => setPriority(event.target.value)} value={priority}>
          <option value="">All</option>
          <option value="low">low</option>
          <option value="medium">medium</option>
          <option value="high">high</option>
          <option value="hot_news">hot_news</option>
        </Select>
        <Select label="Category" onChange={(event) => setCategory(event.target.value)} value={category}>
          <option value="">All</option>
          {(categoriesQuery.data ?? []).map((row) => (
            <option key={row.id} value={row.slug}>
              {row.label_vi}
            </option>
          ))}
        </Select>
        <Input label="Search" onChange={(event) => setSearch(event.target.value)} placeholder="Article title" value={search} />
      </div>

      <Table>
        <thead className="bg-slate-50">
          <tr className="text-left text-xs uppercase tracking-wide text-slate-500">
            <SortableHeader activeKey={sortKey} direction={sortDirection} label="Title" onSort={updateSort} sortKey="title" />
            <SortableHeader activeKey={sortKey} direction={sortDirection} label="Status" onSort={updateSort} sortKey="status" />
            <SortableHeader activeKey={sortKey} direction={sortDirection} label="Priority" onSort={updateSort} sortKey="priority" />
            <SortableHeader activeKey={sortKey} direction={sortDirection} label="Recommendation" onSort={updateSort} sortKey="recommendation" />
            <SortableHeader activeKey={sortKey} direction={sortDirection} label="Overall" onSort={updateSort} sortKey="overall" />
            <SortableHeader activeKey={sortKey} direction={sortDirection} label="Vietnam relevance" onSort={updateSort} sortKey="vietnam_relevance" />
            <SortableHeader activeKey={sortKey} direction={sortDirection} label="Created" onSort={updateSort} sortKey="created_at" />
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100 text-sm">
          {sortedArticles.map((article) => (
            <tr key={article.id}>
              <td className="px-4 py-3">
                <Link className="font-medium text-slate-900 hover:text-brand" to={`/review/${article.id}`}>
                  {article.title}
                </Link>
                <p className="mt-1 text-xs text-slate-500">{article.categories.join(', ') || 'No categories'}</p>
                <div className="mt-1 flex flex-wrap gap-1">
                  {article.flags?.includes('sensitive') ? <Badge tone="warning">sensitive</Badge> : null}
                  {article.flags?.includes('official_source') ? <Badge tone="info">official source</Badge> : null}
                  {article.flags?.includes('fact_check_failed') ? <Badge tone="danger">fact check failed</Badge> : null}
                  {article.flags?.includes('editor_tip') ? <Badge tone="neutral">tip</Badge> : null}
                </div>
              </td>
              <td className="px-4 py-3">
                <div className="flex flex-wrap gap-2">
                  <Badge tone={STATUS_TONE[article.status] ?? 'neutral'}>{article.status}</Badge>
                  {article.needs_human_review ? <Badge tone="warning">needs_review</Badge> : null}
                </div>
              </td>
              <td className="px-4 py-3">
                <Badge tone={article.priority === 'hot_news' ? 'danger' : article.priority === 'high' ? 'warning' : 'info'}>
                  {article.priority}
                </Badge>
              </td>
              <td className="px-4 py-3">
                <Badge tone={RECOMMENDATION_TONE[article.recommendation_publish ?? ''] ?? 'neutral'}>
                  {article.recommendation_publish ?? '—'}
                </Badge>
              </td>
              <td className="px-4 py-3">{formatNumber(article.scores.overall)}</td>
              <td className="px-4 py-3">{formatNumber(article.scores.vietnam_relevance)}</td>
              <td className="px-4 py-3">{formatDateTime(article.created_at)}</td>
            </tr>
          ))}
        </tbody>
      </Table>

      <Pagination page={page} size={12} total={articlesQuery.data?.meta?.total} onPageChange={setPage} />
    </div>
  )
}

interface SortableHeaderProps {
  activeKey: SortKey
  direction: SortDirection
  label: string
  onSort: (key: SortKey) => void
  sortKey: SortKey
}

function SortableHeader({ activeKey, direction, label, onSort, sortKey }: SortableHeaderProps) {
  const isActive = activeKey === sortKey
  const Icon = isActive ? (direction === 'asc' ? ArrowUp : ArrowDown) : ChevronsUpDown
  return (
    <th className="px-4 py-3">
      <button className="inline-flex items-center gap-1 hover:text-slate-900" onClick={() => onSort(sortKey)} type="button">
        {label}
        <Icon className="h-3.5 w-3.5" />
      </button>
    </th>
  )
}

function compareArticles(left: Article, right: Article, sortKey: SortKey, direction: SortDirection): number {
  const leftValue = articleSortValue(left, sortKey)
  const rightValue = articleSortValue(right, sortKey)
  const order = direction === 'asc' ? 1 : -1

  if (typeof leftValue === 'number' && typeof rightValue === 'number') {
    return (leftValue - rightValue) * order
  }
  return String(leftValue).localeCompare(String(rightValue)) * order
}

function articleSortValue(article: Article, sortKey: SortKey): number | string {
  if (sortKey === 'attention') {
    // Waiting sensitive topics first, then other waiting drafts, then the rest; newest first inside each group.
    const waiting = article.status === 'draft' && article.needs_human_review
    const sensitive = article.flags?.includes('sensitive')
    const group = waiting && sensitive ? 3 : waiting ? 2 : 1
    return group * 1e13 + new Date(article.created_at).getTime()
  }
  if (sortKey === 'overall' || sortKey === 'vietnam_relevance') {
    return article.scores[sortKey] ?? Number.NEGATIVE_INFINITY
  }
  if (sortKey === 'recommendation') {
    return article.recommendation_publish ?? ''
  }
  if (sortKey === 'created_at') {
    return new Date(article.created_at).getTime()
  }
  return article[sortKey] ?? ''
}
