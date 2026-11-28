import { zodResolver } from '@hookform/resolvers/zod'
import { useEffect } from 'react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'

import { Button } from '../../components/ui/Button'
import { Input } from '../../components/ui/Input'
import { Modal } from '../../components/ui/Modal'
import { Select } from '../../components/ui/Select'
import type { Category, Source } from '../../types/api'

const schema = z.object({
  name: z.string().min(1),
  url: z.string().url(),
  source_type: z.enum(['rss', 'sitemap', 'listing_page']),
  default_category: z.string(),
  language: z.string().min(2),
  crawl_frequency: z.enum(['daily', 'weekly', 'monthly_first_weekday']),
  crawl_weekday: z.string().optional(),
  trust_score: z.coerce.number().min(0).max(10),
  active: z.boolean(),
})

export type SourceFormValues = z.infer<typeof schema>

interface SourceFormModalProps {
  open: boolean
  initialData?: Source | null
  categories: Category[]
  onClose: () => void
  onSubmit: (values: SourceFormValues) => Promise<void>
}

export function SourceFormModal({ open, initialData, categories, onClose, onSubmit }: SourceFormModalProps) {
  const {
    register,
    handleSubmit,
    reset,
    watch,
    formState: { errors, isSubmitting },
  } = useForm<SourceFormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      name: '',
      url: '',
      source_type: 'rss',
      default_category: '',
      language: 'sk',
      crawl_frequency: 'daily',
      crawl_weekday: '',
      trust_score: 5,
      active: true,
    },
  })

  useEffect(() => {
    reset({
      name: initialData?.name ?? '',
      url: initialData?.url ?? '',
      source_type: initialData?.source_type ?? 'rss',
      default_category: initialData?.default_category ?? '',
      language: initialData?.language ?? 'sk',
      crawl_frequency: initialData?.crawl_frequency ?? 'daily',
      crawl_weekday: initialData?.crawl_weekday ?? '',
      trust_score: initialData?.trust_score ?? 5,
      active: initialData?.active ?? true,
    })
  }, [initialData, reset])

  const crawlFrequency = watch('crawl_frequency')

  return (
    <Modal onClose={onClose} open={open} title={initialData ? 'Edit source' : 'New source'}>
      <form
        className="grid gap-4 md:grid-cols-2"
        onSubmit={handleSubmit(async (values) => {
          await onSubmit({
            ...values,
            crawl_weekday: values.crawl_frequency === 'daily' ? undefined : values.crawl_weekday || undefined,
          })
          onClose()
        })}
      >
        <div className="md:col-span-2">
          <Input label="Name" {...register('name')} error={errors.name?.message} />
        </div>
        <div className="md:col-span-2">
          <Input label="URL" {...register('url')} error={errors.url?.message} />
        </div>
        <Select label="Source type" {...register('source_type')} error={errors.source_type?.message}>
          <option value="rss">rss</option>
          <option value="sitemap">sitemap</option>
          <option value="listing_page">listing_page</option>
        </Select>
        <Select label="Default category" {...register('default_category')}>
          <option value="">Unassigned</option>
          {categories.map((category) => (
            <option key={category.id} value={category.slug}>
              {category.label_vi}
            </option>
          ))}
        </Select>
        <Select label="Language" {...register('language')} error={errors.language?.message}>
          <option value="sk">sk</option>
          <option value="en">en</option>
          <option value="vi">vi</option>
        </Select>
        <Select label="Crawl frequency" {...register('crawl_frequency')} error={errors.crawl_frequency?.message}>
          <option value="daily">daily</option>
          <option value="weekly">weekly</option>
          <option value="monthly_first_weekday">monthly_first_weekday</option>
        </Select>
        <Select
          label="Crawl weekday"
          disabled={crawlFrequency === 'daily'}
          {...register('crawl_weekday')}
          error={errors.crawl_weekday?.message}
        >
          <option value="">None</option>
          <option value="monday">monday</option>
          <option value="tuesday">tuesday</option>
          <option value="wednesday">wednesday</option>
          <option value="thursday">thursday</option>
          <option value="friday">friday</option>
          <option value="saturday">saturday</option>
          <option value="sunday">sunday</option>
        </Select>
        <Input label="Trust score" type="number" min={0} max={10} {...register('trust_score')} error={errors.trust_score?.message} />
        <label className="flex items-center gap-3 rounded-xl border border-slate-200 px-4 py-3 text-sm font-medium text-slate-700">
          <input type="checkbox" {...register('active')} />
          Active source
        </label>
        <div className="md:col-span-2 flex justify-end gap-3">
          <Button onClick={onClose} type="button" variant="ghost">
            Cancel
          </Button>
          <Button disabled={isSubmitting} type="submit">
            {isSubmitting ? 'Saving...' : 'Save source'}
          </Button>
        </div>
      </form>
    </Modal>
  )
}
