import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { ArrowDown, ArrowUp, ChevronsUpDown } from 'lucide-react'
import { useNavigate } from 'react-router-dom'

import { Badge } from '../../components/ui/Badge'
import { Button } from '../../components/ui/Button'
import { Modal } from '../../components/ui/Modal'
import { Pagination } from '../../components/ui/Pagination'
import { Select } from '../../components/ui/Select'
import { Spinner } from '../../components/ui/Spinner'
import { Table } from '../../components/ui/Table'
import { api } from '../../lib/api'
import { formatCurrency, formatDateTime, formatScientificCurrency } from '../../lib/format'
import type { ApiResponse, BudgetSummary, LlmUsageDetail, LlmUsageRow } from '../../types/api'

type SortField = 'created_at' | 'updated_at' | 'model' | 'prompt_tokens' | 'completion_tokens' | 'cost_usd' | 'processed_article_id' | 'status' | 'pricing_status'
type SortOrder = 'asc' | 'desc'

export function LLMUsagePage() {
  const navigate = useNavigate()
  const [page, setPage] = useState(1)
  const [tab, setTab] = useState<'usage' | 'summary'>('usage')
  const [model, setModel] = useState('')
  const [sortBy, setSortBy] = useState<SortField>('created_at')
  const [sortOrder, setSortOrder] = useState<SortOrder>('desc')
  const [operation, setOperation] = useState('')
  const [status, setStatus] = useState('')
  const [pricingStatus, setPricingStatus] = useState('')
  const [selectedUsageId, setSelectedUsageId] = useState<string | null>(null)

  const usageQuery = useQuery({
    queryKey: ['llm-usage', page, model, operation, status, pricingStatus, sortBy, sortOrder],
    queryFn: async () => {
      const response = await api.get<ApiResponse<LlmUsageRow[]>>('/admin/budget/llm-usage', {
        params: {
          page,
          size: 20,
          model: model || undefined,
          operation: operation || undefined,
          status: status || undefined,
          pricing_status: pricingStatus || undefined,
          sort_by: sortBy,
          sort_order: sortOrder,
        },
      })
      return response.data
    },
  })

  const operationsQuery = useQuery({
    queryKey: ['llm-usage-operations'],
    queryFn: async () => {
      const response = await api.get<ApiResponse<string[]>>('/admin/budget/llm-operations')
      return response.data.data
    },
  })

  const detailQuery = useQuery({
    queryKey: ['llm-usage-detail', selectedUsageId],
    queryFn: async () => {
      const response = await api.get<ApiResponse<LlmUsageDetail>>(`/admin/budget/llm-usage/${selectedUsageId}`)
      return response.data.data
    },
    enabled: Boolean(selectedUsageId),
  })

  const modelsQuery = useQuery({
    queryKey: ['llm-usage-models'],
    queryFn: async () => {
      const response = await api.get<ApiResponse<string[]>>('/admin/budget/llm-models')
      return response.data.data
    },
  })

  const summaryQuery = useQuery({
    queryKey: ['llm-budget-summary'],
    queryFn: async () => {
      const response = await api.get<ApiResponse<BudgetSummary>>('/admin/budget/summary')
      return response.data.data
    },
  })

  if (usageQuery.isLoading || modelsQuery.isLoading || operationsQuery.isLoading || summaryQuery.isLoading) {
    return <Spinner />
  }

  const summary = summaryQuery.data
  const changeSort = (field: SortField) => {
    setPage(1)
    if (field === sortBy) {
      setSortOrder((current) => (current === 'asc' ? 'desc' : 'asc'))
      return
    }
    setSortBy(field)
    setSortOrder('asc')
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-semibold text-slate-950">LLM / Budget</h1>
        <p className="mt-1 text-sm text-slate-500">Track model usage and compare spend against the monthly budget.</p>
      </div>

      <div className="flex gap-3">
        <button
          className={`rounded-xl px-4 py-2 text-sm font-medium ${tab === 'usage' ? 'bg-slate-900 text-white' : 'bg-white text-slate-600 ring-1 ring-slate-200'}`}
          onClick={() => setTab('usage')}
          type="button"
        >
          Usage entries
        </button>
        <button
          className={`rounded-xl px-4 py-2 text-sm font-medium ${tab === 'summary' ? 'bg-slate-900 text-white' : 'bg-white text-slate-600 ring-1 ring-slate-200'}`}
          onClick={() => setTab('summary')}
          type="button"
        >
          Monthly summary
        </button>
      </div>

      {tab === 'summary' ? (
        <div className="max-w-3xl rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <p className="text-sm uppercase tracking-wide text-slate-400">{summary?.month}</p>
          <h2 className="mt-2 text-3xl font-semibold text-slate-950">{formatCurrency(summary?.spent_usd ?? 0)}</h2>
          <p className="mt-1 text-sm text-slate-500">Current month spend</p>
          <div className="mt-5 h-3 rounded-full bg-slate-100">
            <div
              className="h-3 rounded-full bg-brand"
              style={{ width: `${summary ? Math.min((summary.spent_usd / summary.budget_limit_usd) * 100, 100) : 0}%` }}
            />
          </div>
          <div className="mt-5 grid gap-4 md:grid-cols-3">
            <SummaryCard label="Budget" value={formatCurrency(summary?.budget_limit_usd ?? 0)} />
            <SummaryCard label="Remaining" value={formatCurrency(summary?.remaining_usd ?? 0)} />
            <SummaryCard label="Entries" value={String(summary?.usage_count ?? 0)} />
          </div>
        </div>
      ) : (
        <>
          <div className="grid gap-4 md:grid-cols-4">
            <Select
              label="Model"
              onChange={(event) => {
                setModel(event.target.value)
                setPage(1)
              }}
              value={model}
            >
              <option value="">All models</option>
              {(modelsQuery.data ?? []).map((modelName) => (
                <option key={modelName} value={modelName}>
                  {modelName}
                </option>
              ))}
            </Select>
            <Select label="Operation" onChange={(event) => { setOperation(event.target.value); setPage(1) }} value={operation}>
              <option value="">All operations</option>
              {(operationsQuery.data ?? []).map((value) => <option key={value} value={value}>{value}</option>)}
            </Select>
            <Select label="Status" onChange={(event) => { setStatus(event.target.value); setPage(1) }} value={status}>
              <option value="">All statuses</option>
              {['started', 'completed', 'partial', 'failed'].map((value) => <option key={value} value={value}>{value}</option>)}
            </Select>
            <Select label="Pricing" onChange={(event) => { setPricingStatus(event.target.value); setPage(1) }} value={pricingStatus}>
              <option value="">All pricing</option>
              {['exact', 'estimated', 'missing', 'unavailable'].map((value) => <option key={value} value={value}>{value}</option>)}
            </Select>
          </div>
          <Table>
            <thead className="bg-slate-50">
              <tr className="text-left text-xs uppercase tracking-wide text-slate-500">
                <SortableHeader activeField={sortBy} field="created_at" label="When" order={sortOrder} onSort={changeSort} />
                <SortableHeader activeField={sortBy} field="model" label="Model" order={sortOrder} onSort={changeSort} />
                <th className="px-4 py-3">Operations</th>
                <SortableHeader activeField={sortBy} field="status" label="Status" order={sortOrder} onSort={changeSort} />
                <SortableHeader activeField={sortBy} field="pricing_status" label="Pricing" order={sortOrder} onSort={changeSort} />
                <SortableHeader
                  activeField={sortBy}
                  field="prompt_tokens"
                  label="Prompt tokens"
                  order={sortOrder}
                  onSort={changeSort}
                />
                <th className="px-4 py-3">Steps</th>
                <th className="px-4 py-3">Details</th>
                <SortableHeader
                  activeField={sortBy}
                  field="completion_tokens"
                  label="Completion tokens"
                  order={sortOrder}
                  onSort={changeSort}
                />
                <SortableHeader activeField={sortBy} field="cost_usd" label="Cost" order={sortOrder} onSort={changeSort} />
                <SortableHeader
                  activeField={sortBy}
                  field="processed_article_id"
                  label="Article"
                  order={sortOrder}
                  onSort={changeSort}
                />
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-sm">
              {(usageQuery.data?.data ?? []).map((row) => (
                <tr
                  key={row.id}
                  className={row.processed_article_id ? 'cursor-pointer transition hover:bg-slate-50 focus:bg-slate-50 focus:outline-none' : ''}
                  onClick={row.processed_article_id ? () => navigate(`/review/${row.processed_article_id}`) : undefined}
                  onKeyDown={
                    row.processed_article_id
                      ? (event) => {
                          if (event.key === 'Enter' || event.key === ' ') {
                            event.preventDefault()
                            navigate(`/review/${row.processed_article_id}`)
                          }
                        }
                      : undefined
                  }
                  tabIndex={row.processed_article_id ? 0 : undefined}
                >
                  <td className="px-4 py-3">{formatDateTime(row.created_at)}</td>
                  <td className="px-4 py-3">
                    <Badge tone="info">{row.model}</Badge>
                  </td>
                  <td className="px-4 py-3">{row.operations.join(', ')}</td>
                  <td className="px-4 py-3"><UsageBadge value={row.status} /></td>
                  <td className="px-4 py-3"><UsageBadge value={row.pricing_status} /></td>
                  <td className="px-4 py-3">{row.prompt_tokens}</td>
                  <td className="px-4 py-3">{row.completion_tokens}</td>
                  <td className="px-4 py-3">{formatScientificCurrency(row.cost_usd)}</td>
                  <td className="px-4 py-3">{row.processed_article_id ?? '—'}</td>
                  <td className="px-4 py-3">{row.step_count}</td>
                  <td className="px-4 py-3">
                    <Button
                      onClick={(event) => {
                        event.stopPropagation()
                        setSelectedUsageId(row.id)
                      }}
                      variant="ghost"
                    >
                      Details
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </Table>
          <Pagination page={page} size={20} total={usageQuery.data?.meta?.total} onPageChange={setPage} />
          <UsageDetailModal detail={detailQuery.data} loading={detailQuery.isLoading} onClose={() => setSelectedUsageId(null)} open={Boolean(selectedUsageId)} />
        </>
      )}
    </div>
  )
}

function UsageBadge({ value }: { value: string }) {
  const tone = value === 'completed' || value === 'exact' ? 'success' : value === 'failed' || value === 'missing' ? 'danger' : 'warning'
  return <Badge tone={tone}>{value}</Badge>
}

function UsageDetailModal({ detail, loading, onClose, open }: { detail?: LlmUsageDetail; loading: boolean; onClose: () => void; open: boolean }) {
  return (
    <Modal onClose={onClose} open={open} title="LLM usage steps">
      {loading || !detail ? <Spinner /> : (
        <div className="space-y-4">
          {detail.usage_details.map((step) => (
            <div className="rounded-xl border border-slate-200 p-4" key={step.attempt_id}>
              <div className="flex flex-wrap items-center gap-2">
                <p className="font-semibold text-slate-900">{step.operation}</p>
                <UsageBadge value={step.status} />
                <UsageBadge value={step.pricing_status} />
              </div>
              <div className="mt-3 grid gap-2 text-sm text-slate-600 md:grid-cols-2">
                <p>Provider: {step.provider}</p>
                <p>Cost: {formatScientificCurrency(Number(step.cost_usd))}</p>
                <p>Prompt tokens: {step.prompt_tokens}</p>
                <p>Completion tokens: {step.completion_tokens}</p>
                <p>Started: {formatDateTime(step.started_at)}</p>
                <p>Finished: {formatDateTime(step.finished_at)}</p>
                {step.error_type ? <p>Error type: {step.error_type}</p> : null}
              </div>
              <pre className="mt-3 overflow-x-auto rounded-lg bg-slate-50 p-3 text-xs text-slate-600">{JSON.stringify(step.token_details, null, 2)}</pre>
            </div>
          ))}
        </div>
      )}
    </Modal>
  )
}

function SortableHeader({
  activeField,
  field,
  label,
  order,
  onSort,
}: {
  activeField: SortField
  field: SortField
  label: string
  order: SortOrder
  onSort: (field: SortField) => void
}) {
  const isActive = activeField === field
  const Icon = isActive ? (order === 'asc' ? ArrowUp : ArrowDown) : ChevronsUpDown

  return (
    <th className="px-4 py-3">
      <button
        aria-label={`Sort by ${label}${isActive ? ` ${order === 'asc' ? 'descending' : 'ascending'}` : ''}`}
        className="inline-flex items-center gap-1.5 font-semibold hover:text-slate-900"
        onClick={() => onSort(field)}
        type="button"
      >
        {label}
        <Icon className="h-3.5 w-3.5" />
      </button>
    </th>
  )
}

function SummaryCard({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-2xl border border-slate-100 bg-slate-50 p-4">
      <p className="text-xs uppercase tracking-wide text-slate-400">{label}</p>
      <p className="mt-2 text-lg font-semibold text-slate-950">{value}</p>
    </div>
  )
}
