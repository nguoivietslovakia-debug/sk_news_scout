import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'

import { Badge } from '../../components/ui/Badge'
import { Button } from '../../components/ui/Button'
import { Input } from '../../components/ui/Input'
import { Modal } from '../../components/ui/Modal'
import { Pagination } from '../../components/ui/Pagination'
import { Spinner } from '../../components/ui/Spinner'
import { Table } from '../../components/ui/Table'
import { api } from '../../lib/api'
import { formatDateTime } from '../../lib/format'
import { queryClient } from '../../lib/queryClient'
import type { ApiResponse, Category } from '../../types/api'

const schema = z.object({
  slug: z.string().min(1),
  label_vi: z.string().min(1),
  navigation_group: z.string(),
  active: z.boolean(),
})

type CategoryFormValues = z.infer<typeof schema>

export function CategoriesPage() {
  const [page, setPage] = useState(1)
  const [active, setActive] = useState('')
  const [selectedCategory, setSelectedCategory] = useState<Category | null>(null)
  const [isOpen, setOpen] = useState(false)
  const { register, handleSubmit, reset, formState } = useForm<CategoryFormValues>({
    resolver: zodResolver(schema),
    defaultValues: { slug: '', label_vi: '', navigation_group: '', active: true },
  })

  useEffect(() => {
    reset({
      slug: selectedCategory?.slug ?? '',
      label_vi: selectedCategory?.label_vi ?? '',
      navigation_group: selectedCategory?.navigation_group ?? '',
      active: selectedCategory?.active ?? true,
    })
  }, [selectedCategory, reset])

  const categoriesQuery = useQuery({
    queryKey: ['admin-categories', page, active],
    queryFn: async () => {
      const response = await api.get<ApiResponse<Category[]>>('/admin/categories', {
        params: { page, size: 12, active: active === '' ? undefined : active === 'true' },
      })
      return response.data
    },
  })

  const saveMutation = useMutation({
    mutationFn: async (values: CategoryFormValues) => {
      if (selectedCategory) {
        await api.patch(`/admin/categories/${selectedCategory.id}`, values)
      } else {
        await api.post('/admin/categories', values)
      }
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['admin-categories'] })
      setOpen(false)
    },
  })

  if (categoriesQuery.isLoading) {
    return <Spinner />
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-semibold text-slate-950">Categories</h1>
          <p className="mt-1 text-sm text-slate-500">Maintain editorial taxonomy and navigation groupings.</p>
        </div>
        <Button
          onClick={() => {
            setSelectedCategory(null)
            setOpen(true)
          }}
        >
          New category
        </Button>
      </div>

      <div className="max-w-xs">
        <label className="flex flex-col gap-2 text-sm font-medium text-slate-700">
          <span>Status</span>
          <select className="rounded-lg border border-slate-200 px-3 py-2" onChange={(event) => setActive(event.target.value)} value={active}>
            <option value="">All</option>
            <option value="true">Active</option>
            <option value="false">Inactive</option>
          </select>
        </label>
      </div>

      <Table>
        <thead className="bg-slate-50">
          <tr className="text-left text-xs uppercase tracking-wide text-slate-500">
            <th className="px-4 py-3">Slug</th>
            <th className="px-4 py-3">Label</th>
            <th className="px-4 py-3">Navigation group</th>
            <th className="px-4 py-3">Status</th>
            <th className="px-4 py-3">Updated</th>
            <th className="px-4 py-3" />
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100 text-sm">
          {(categoriesQuery.data?.data ?? []).map((category) => (
            <tr key={category.id}>
              <td className="px-4 py-3 font-medium text-slate-900">{category.slug}</td>
              <td className="px-4 py-3">{category.label_vi}</td>
              <td className="px-4 py-3">{category.navigation_group || '—'}</td>
              <td className="px-4 py-3">
                <Badge tone={category.active ? 'success' : 'neutral'}>{category.active ? 'Active' : 'Inactive'}</Badge>
              </td>
              <td className="px-4 py-3">{formatDateTime(category.updated_at)}</td>
              <td className="px-4 py-3 text-right">
                <Button
                  onClick={() => {
                    setSelectedCategory(category)
                    setOpen(true)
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

      <Pagination page={page} size={12} total={categoriesQuery.data?.meta?.total} onPageChange={setPage} />

      <Modal onClose={() => setOpen(false)} open={isOpen} title={selectedCategory ? 'Edit category' : 'New category'}>
        <form className="grid gap-4" onSubmit={handleSubmit(async (values) => saveMutation.mutateAsync(values))}>
          <Input label="Slug" {...register('slug')} error={formState.errors.slug?.message} />
          <Input label="Vietnamese label" {...register('label_vi')} error={formState.errors.label_vi?.message} />
          <Input label="Navigation group" {...register('navigation_group')} error={formState.errors.navigation_group?.message} />
          <label className="flex items-center gap-3 rounded-xl border border-slate-200 px-4 py-3 text-sm font-medium text-slate-700">
            <input type="checkbox" {...register('active')} />
            Active category
          </label>
          <div className="flex justify-end gap-3">
            <Button onClick={() => setOpen(false)} type="button" variant="ghost">
              Cancel
            </Button>
            <Button disabled={saveMutation.isPending} type="submit">
              {saveMutation.isPending ? 'Saving...' : 'Save category'}
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
