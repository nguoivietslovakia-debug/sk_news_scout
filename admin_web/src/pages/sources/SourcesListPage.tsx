import { useMutation, useQuery } from '@tanstack/react-query'
import { useMemo, useState } from 'react'

import { Badge } from '../../components/ui/Badge'
import { Button } from '../../components/ui/Button'
import { Input } from '../../components/ui/Input'
import { Pagination } from '../../components/ui/Pagination'
import { Select } from '../../components/ui/Select'
import { Spinner } from '../../components/ui/Spinner'
import { Table } from '../../components/ui/Table'
import { api } from '../../lib/api'
import { formatDateTime } from '../../lib/format'
import { queryClient } from '../../lib/queryClient'
import type { ApiResponse, Category, Source } from '../../types/api'
import { SourceFormModal, type SourceFormValues } from './SourceFormModal'

export function SourcesListPage() {
  const [page, setPage] = useState(1)
  const [search, setSearch] = useState('')
  const [active, setActive] = useState('')
  const [sourceType, setSourceType] = useState('')
  const [selectedSource, setSelectedSource] = useState<Source | null>(null)
  const [isModalOpen, setModalOpen] = useState(false)

  const sourcesQuery = useQuery({
    queryKey: ['sources', page, search, active, sourceType],
    queryFn: async () => {
      const response = await api.get<ApiResponse<Source[]>>('/admin/sources', {
        params: {
          page,
          size: 10,
          search: search || undefined,
          active: active === '' ? undefined : active === 'true',
          source_type: sourceType || undefined,
        },
      })
      return response.data
    },
  })

  const categoriesQuery = useQuery({
    queryKey: ['categories', 'source-form'],
    queryFn: async () => {
      const response = await api.get<ApiResponse<Category[]>>('/admin/categories', { params: { page: 1, size: 100, active: true } })
      return response.data.data
    },
  })

  const saveMutation = useMutation({
    mutationFn: async (values: SourceFormValues) => {
      const payload = { ...values, crawl_weekday: values.crawl_weekday || null }
      if (selectedSource) {
        await api.patch(`/admin/sources/${selectedSource.id}`, payload)
      } else {
        await api.post('/admin/sources', payload)
      }
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['sources'] })
    },
  })

  const rows = useMemo(() => sourcesQuery.data?.data ?? [], [sourcesQuery.data?.data])

  if (sourcesQuery.isLoading || categoriesQuery.isLoading) {
    return <Spinner />
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-semibold text-slate-950">Sources</h1>
          <p className="mt-1 text-sm text-slate-500">Manage crawl feeds, schedules, defaults, and trust scores.</p>
        </div>
        <Button
          onClick={() => {
            setSelectedSource(null)
            setModalOpen(true)
          }}
        >
          New source
        </Button>
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        <Input label="Search" onChange={(event) => setSearch(event.target.value)} placeholder="Name or URL" value={search} />
        <Select label="Active" onChange={(event) => setActive(event.target.value)} value={active}>
          <option value="">All</option>
          <option value="true">Active</option>
          <option value="false">Inactive</option>
        </Select>
        <Select label="Source type" onChange={(event) => setSourceType(event.target.value)} value={sourceType}>
          <option value="">All</option>
          <option value="rss">rss</option>
          <option value="sitemap">sitemap</option>
          <option value="listing_page">listing_page</option>
        </Select>
      </div>

      <Table>
        <thead className="bg-slate-50">
          <tr className="text-left text-xs uppercase tracking-wide text-slate-500">
            <th className="px-4 py-3">Name</th>
            <th className="px-4 py-3">Type</th>
            <th className="px-4 py-3">Frequency</th>
            <th className="px-4 py-3">Trust</th>
            <th className="px-4 py-3">Status</th>
            <th className="px-4 py-3">Last crawled</th>
            <th className="px-4 py-3" />
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100 text-sm">
          {rows.map((source) => (
            <tr key={source.id}>
              <td className="px-4 py-3">
                <p className="font-medium text-slate-900">{source.name}</p>
                <p className="mt-1 max-w-md truncate text-xs text-slate-500">{source.url}</p>
              </td>
              <td className="px-4 py-3">{source.source_type}</td>
              <td className="px-4 py-3">{source.crawl_frequency}</td>
              <td className="px-4 py-3">{source.trust_score}/10</td>
              <td className="px-4 py-3">
                <Badge tone={source.active ? 'success' : 'neutral'}>{source.active ? 'Active' : 'Inactive'}</Badge>
              </td>
              <td className="px-4 py-3">{formatDateTime(source.last_crawled_at)}</td>
              <td className="px-4 py-3 text-right">
                <Button
                  onClick={() => {
                    setSelectedSource(source)
                    setModalOpen(true)
                  }}
                  variant="ghost"
                >
                  Edit
                </Button>
              </td>
            </tr>
          ))}
        </tbody>
      </Table>

      <Pagination page={page} size={10} total={sourcesQuery.data?.meta?.total} onPageChange={setPage} />

      <SourceFormModal
        categories={categoriesQuery.data ?? []}
        initialData={selectedSource}
        onClose={() => setModalOpen(false)}
        onSubmit={async (values) => {
          await saveMutation.mutateAsync(values)
        }}
        open={isModalOpen}
      />
    </div>
  )
}
