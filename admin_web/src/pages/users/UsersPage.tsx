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
import { Select } from '../../components/ui/Select'
import { Spinner } from '../../components/ui/Spinner'
import { Table } from '../../components/ui/Table'
import { api } from '../../lib/api'
import { formatDateTime } from '../../lib/format'
import { queryClient } from '../../lib/queryClient'
import type { ApiResponse, UserRecord } from '../../types/api'

const createSchema = z.object({
  email: z.string().email(),
  password: z.string().min(8),
  role: z.enum(['admin', 'editor', 'viewer']),
})

const updateSchema = z.object({
  role: z.enum(['admin', 'editor', 'viewer']),
  active: z.boolean(),
})

type CreateUserValues = z.infer<typeof createSchema>
type UpdateUserValues = z.infer<typeof updateSchema>

export function UsersPage() {
  const [page, setPage] = useState(1)
  const [roleFilter, setRoleFilter] = useState('')
  const [activeFilter, setActiveFilter] = useState('')
  const [selectedUser, setSelectedUser] = useState<UserRecord | null>(null)
  const [isCreateOpen, setCreateOpen] = useState(false)
  const [isEditOpen, setEditOpen] = useState(false)

  const createForm = useForm<CreateUserValues>({
    resolver: zodResolver(createSchema),
    defaultValues: { email: '', password: '', role: 'viewer' },
  })
  const editForm = useForm<UpdateUserValues>({
    resolver: zodResolver(updateSchema),
    defaultValues: { role: 'viewer', active: true },
  })

  useEffect(() => {
    if (!selectedUser) {
      return
    }
    editForm.reset({ role: selectedUser.role, active: selectedUser.active })
  }, [editForm, selectedUser])

  const usersQuery = useQuery({
    queryKey: ['users', page, roleFilter, activeFilter],
    queryFn: async () => {
      const response = await api.get<ApiResponse<UserRecord[]>>('/admin/users', {
        params: {
          page,
          size: 12,
          role: roleFilter || undefined,
          active: activeFilter === '' ? undefined : activeFilter === 'true',
        },
      })
      return response.data
    },
  })

  const createMutation = useMutation({
    mutationFn: async (values: CreateUserValues) => {
      await api.post('/admin/auth/register', values)
    },
    onSuccess: async () => {
      setCreateOpen(false)
      createForm.reset()
      await queryClient.invalidateQueries({ queryKey: ['users'] })
    },
  })

  const updateMutation = useMutation({
    mutationFn: async (values: UpdateUserValues) => {
      if (!selectedUser) {
        return
      }
      await api.patch(`/admin/users/${selectedUser.id}`, values)
    },
    onSuccess: async () => {
      setEditOpen(false)
      await queryClient.invalidateQueries({ queryKey: ['users'] })
    },
  })

  const deactivateMutation = useMutation({
    mutationFn: async (userId: string) => {
      await api.delete(`/admin/users/${userId}`)
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['users'] })
    },
  })

  if (usersQuery.isLoading) {
    return <Spinner />
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-semibold text-slate-950">Users</h1>
          <p className="mt-1 text-sm text-slate-500">Create accounts and manage admin, editor, and viewer access.</p>
        </div>
        <Button onClick={() => setCreateOpen(true)}>New user</Button>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Select label="Role" onChange={(event) => setRoleFilter(event.target.value)} value={roleFilter}>
          <option value="">All</option>
          <option value="admin">admin</option>
          <option value="editor">editor</option>
          <option value="viewer">viewer</option>
        </Select>
        <Select label="Status" onChange={(event) => setActiveFilter(event.target.value)} value={activeFilter}>
          <option value="">All</option>
          <option value="true">Active</option>
          <option value="false">Inactive</option>
        </Select>
      </div>

      <Table>
        <thead className="bg-slate-50">
          <tr className="text-left text-xs uppercase tracking-wide text-slate-500">
            <th className="px-4 py-3">Email</th>
            <th className="px-4 py-3">Role</th>
            <th className="px-4 py-3">Status</th>
            <th className="px-4 py-3">Created</th>
            <th className="px-4 py-3" />
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100 text-sm">
          {(usersQuery.data?.data ?? []).map((user) => (
            <tr key={user.id}>
              <td className="px-4 py-3 font-medium text-slate-900">{user.email}</td>
              <td className="px-4 py-3">{user.role}</td>
              <td className="px-4 py-3">
                <Badge tone={user.active ? 'success' : 'neutral'}>{user.active ? 'Active' : 'Inactive'}</Badge>
              </td>
              <td className="px-4 py-3">{formatDateTime(user.created_at)}</td>
              <td className="px-4 py-3 text-right">
                <div className="flex justify-end gap-2">
                  <Button
                    onClick={() => {
                      setSelectedUser(user)
                      setEditOpen(true)
                    }}
                    variant="ghost"
                  >
                    Edit
                  </Button>
                  {user.active ? (
                    <Button onClick={() => deactivateMutation.mutate(user.id)} variant="danger">
                      Disable
                    </Button>
                  ) : null}
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </Table>

      <Pagination page={page} size={12} total={usersQuery.data?.meta?.total} onPageChange={setPage} />

      <Modal onClose={() => setCreateOpen(false)} open={isCreateOpen} title="New user">
        <form className="grid gap-4" onSubmit={createForm.handleSubmit(async (values) => createMutation.mutateAsync(values))}>
          <Input label="Email" {...createForm.register('email')} error={createForm.formState.errors.email?.message} />
          <Input
            label="Password"
            type="password"
            {...createForm.register('password')}
            error={createForm.formState.errors.password?.message}
          />
          <Select label="Role" {...createForm.register('role')} error={createForm.formState.errors.role?.message}>
            <option value="viewer">viewer</option>
            <option value="editor">editor</option>
            <option value="admin">admin</option>
          </Select>
          <div className="flex justify-end gap-3">
            <Button onClick={() => setCreateOpen(false)} type="button" variant="ghost">
              Cancel
            </Button>
            <Button disabled={createMutation.isPending} type="submit">
              {createMutation.isPending ? 'Creating...' : 'Create user'}
            </Button>
          </div>
        </form>
      </Modal>

      <Modal onClose={() => setEditOpen(false)} open={isEditOpen} title="Edit user">
        <form className="grid gap-4" onSubmit={editForm.handleSubmit(async (values) => updateMutation.mutateAsync(values))}>
          <Select label="Role" {...editForm.register('role')} error={editForm.formState.errors.role?.message}>
            <option value="viewer">viewer</option>
            <option value="editor">editor</option>
            <option value="admin">admin</option>
          </Select>
          <label className="flex items-center gap-3 rounded-xl border border-slate-200 px-4 py-3 text-sm font-medium text-slate-700">
            <input type="checkbox" {...editForm.register('active')} />
            Active account
          </label>
          <div className="flex justify-end gap-3">
            <Button onClick={() => setEditOpen(false)} type="button" variant="ghost">
              Cancel
            </Button>
            <Button disabled={updateMutation.isPending} type="submit">
              {updateMutation.isPending ? 'Saving...' : 'Save changes'}
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
