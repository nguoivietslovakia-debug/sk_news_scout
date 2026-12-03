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
  include_pattern: z.string().optional(),
  exclude_pattern: z.string().optional(),
  link_selector: z.string().optional(),
  max_items: z.coerce.number().int().min(1).max(200).optional(),
  images_allowed: z.boolean(),
  image_credit: z.string().max(80).optional(),
})

type SourceFormFields = z.infer<typeof schema>

export interface SourceConfig {
  include_pattern?: string
  exclude_pattern?: string
  link_selector?: string
  max_items?: number
  images_allowed?: boolean
  image_credit?: string
}

export type SourceFormValues = Omit<
  SourceFormFields,
  'include_pattern' | 'exclude_pattern' | 'link_selector' | 'max_items' | 'images_allowed' | 'image_credit'
> & {
  config: SourceConfig
}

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
  } = useForm<SourceFormFields>({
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
      include_pattern: '',
      exclude_pattern: '',
      link_selector: '',
      max_items: 30,
      images_allowed: false,
      image_credit: '',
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
      include_pattern: initialData?.config?.include_pattern ?? '',
      exclude_pattern: initialData?.config?.exclude_pattern ?? '',
      link_selector: initialData?.config?.link_selector ?? '',
      max_items: initialData?.config?.max_items ?? 30,
      images_allowed: initialData?.config?.images_allowed ?? false,
      image_credit: initialData?.config?.image_credit ?? '',
    })
  }, [initialData, reset])

  const crawlFrequency = watch('crawl_frequency')

  return (
    <Modal onClose={onClose} open={open} title={initialData ? 'Edit source' : 'New source'}>
      <form
        className="grid gap-4 md:grid-cols-2"
        onSubmit={handleSubmit(async (values) => {
          const { include_pattern, exclude_pattern, link_selector, max_items, images_allowed, image_credit, ...rest } = values
          const config: SourceConfig = {}
          if (include_pattern?.trim()) config.include_pattern = include_pattern.trim()
          if (exclude_pattern?.trim()) config.exclude_pattern = exclude_pattern.trim()
          if (link_selector?.trim()) config.link_selector = link_selector.trim()
          if (max_items) config.max_items = max_items
          if (images_allowed) config.images_allowed = true
          if (image_credit?.trim()) config.image_credit = image_credit.trim()
          await onSubmit({
            ...rest,
            config,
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
        <div className="md:col-span-2 grid gap-4 rounded-xl border border-slate-200 p-4 md:grid-cols-2">
          <p className="md:col-span-2 text-xs text-slate-500">
            Crawl tuning (optional). Patterns are regular expressions matched against the article URL. For listing pages a
            CSS link selector (e.g. <code>.news-list a</code>) is more reliable than the automatic link detection.
          </p>
          <Input label="Include URL pattern" placeholder="e.g. sprava=" {...register('include_pattern')} />
          <Input label="Exclude URL pattern" placeholder="e.g. /foto/|/video/" {...register('exclude_pattern')} />
          <Input label="Link CSS selector" placeholder="e.g. .press-list a" {...register('link_selector')} />
          <Input label="Max items per crawl" type="number" min={1} max={200} {...register('max_items')} error={errors.max_items?.message} />
        </div>
        <div className="md:col-span-2 grid gap-4 rounded-xl border border-slate-200 p-4 md:grid-cols-2">
          <p className="md:col-span-2 text-xs text-slate-500">
            Photos. Enable only when you have a licence or the publisher's permission to republish its photos. The credit is
            added under the article (e.g. <code>Ảnh: TASR</code>). Otherwise an illustration is generated.
          </p>
          <label className="flex items-center gap-3 rounded-xl border border-slate-200 px-4 py-3 text-sm font-medium text-slate-700">
            <input type="checkbox" {...register('images_allowed')} />
            Photos may be used (licence / permission)
          </label>
          <Input label="Photo credit" placeholder="e.g. TASR" {...register('image_credit')} error={errors.image_credit?.message} />
        </div>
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
