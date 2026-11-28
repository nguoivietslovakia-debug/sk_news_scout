import { useMutation, useQuery } from '@tanstack/react-query'
import { Badge } from '../../components/ui/Badge'
import { Button } from '../../components/ui/Button'
import { Pagination } from '../../components/ui/Pagination'
import { Spinner } from '../../components/ui/Spinner'
import { Table } from '../../components/ui/Table'
import { api } from '../../lib/api'
import { formatDateTime, formatNumber } from '../../lib/format'
import { queryClient } from '../../lib/queryClient'
import type { ApiResponse, CrawlRun } from '../../types/api'
import { useState } from 'react'

const STAT_KEYS = [
  'raw_created',
  'out_of_scope',
  'duplicates',
  'drafted',
  'rejected',
  'archived',
  'human_review',
  'failed',
] as const

export function CrawlRunsPage() {
  const [page, setPage] = useState(1)

  const crawlRunsQuery = useQuery({
    queryKey: ['crawl-runs', page],
    queryFn: async () => {
      const response = await api.get<ApiResponse<CrawlRun[]>>('/admin/crawl/runs', { params: { page, size: 20 } })
      return response.data
    },
  })

  const triggerMutation = useMutation({
    mutationFn: async () => {
      await api.post('/admin/crawl/run')
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['crawl-runs'] })
    },
  })

  if (crawlRunsQuery.isLoading) {
    return <Spinner />
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-semibold text-slate-950">Crawl history</h1>
          <p className="mt-1 text-sm text-slate-500">Inspect crawl runs and manually trigger a new fetch cycle.</p>
        </div>
        <Button disabled={triggerMutation.isPending} onClick={() => triggerMutation.mutate()}>
          {triggerMutation.isPending ? 'Running...' : 'Run crawl now'}
        </Button>
      </div>

      <Table>
        <thead className="bg-slate-50">
          <tr className="text-left text-xs uppercase tracking-wide text-slate-500">
            <th className="px-4 py-3">Started</th>
            <th className="px-4 py-3">Status</th>
            <th className="px-4 py-3">Trigger</th>
            <th className="px-4 py-3">Candidates</th>
            <th className="px-4 py-3">Pipeline stats</th>
            <th className="px-4 py-3">Finished</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100 text-sm">
          {(crawlRunsQuery.data?.data ?? []).map((run) => (
            <tr key={run.id}>
              <td className="px-4 py-3">{formatDateTime(run.started_at)}</td>
              <td className="px-4 py-3">
                <Badge tone={run.status === 'success' ? 'success' : run.status === 'failed' ? 'danger' : 'warning'}>
                  {run.status}
                </Badge>
              </td>
              <td className="px-4 py-3">{run.triggered_by}</td>
              <td className="px-4 py-3">{formatNumber(run.stats.candidates)}</td>
              <td className="px-4 py-3">
                <div className="flex max-w-3xl flex-wrap gap-2">
                  {STAT_KEYS.map((key) => (
                    <Badge key={key} tone={statTone(key, run.stats[key])}>
                      {key}: {formatNumber(run.stats[key])}
                    </Badge>
                  ))}
                </div>
              </td>
              <td className="px-4 py-3">{formatDateTime(run.finished_at)}</td>
            </tr>
          ))}
        </tbody>
      </Table>

      <Pagination page={page} size={20} total={crawlRunsQuery.data?.meta?.total} onPageChange={setPage} />
    </div>
  )
}

function statTone(key: string, value: unknown): 'neutral' | 'success' | 'warning' | 'danger' | 'info' {
  if (key === 'drafted' || key === 'raw_created') return 'success'
  if (key === 'failed' || key === 'rejected') return Number(value ?? 0) > 0 ? 'danger' : 'neutral'
  if (key === 'archived' || key === 'human_review') return Number(value ?? 0) > 0 ? 'warning' : 'neutral'
  if (key === 'out_of_scope' || key === 'duplicates') return 'info'
  return 'neutral'
}
