import { useMutation, useQuery } from '@tanstack/react-query'
import { Controller, useForm } from 'react-hook-form'
import { useEffect, useMemo, useState } from 'react'
import { ArrowLeft, History, Star } from 'lucide-react'
import { Link, useNavigate, useParams } from 'react-router-dom'

import { MarkdownEditor } from '../../components/MarkdownEditor'
import { Badge } from '../../components/ui/Badge'
import { Button } from '../../components/ui/Button'
import { Input } from '../../components/ui/Input'
import { Modal } from '../../components/ui/Modal'
import { Spinner } from '../../components/ui/Spinner'
import { Textarea } from '../../components/ui/Textarea'
import { api, getApiErrorMessage, resolveApiUrl, unwrapApiData } from '../../lib/api'
import { formatNumber } from '../../lib/format'
import { queryClient } from '../../lib/queryClient'
import type { ApiResponse, Article, Category, SourceImage } from '../../types/api'
import { ArticleHistoryDrawer } from './ArticleHistoryDrawer'

interface ArticleFormValues {
  title: string
  slug: string
  summary: string
  content: string
  categories: string[]
  tagsText: string
  flagsText: string
  priority: string
  status: string
  needs_human_review: boolean
  seo_title: string
  seo_description: string
}

export function ArticleEditorPage() {
  const { articleId = '' } = useParams()
  const navigate = useNavigate()
  const [isHistoryOpen, setHistoryOpen] = useState(false)
  const [pendingCoverImage, setPendingCoverImage] = useState<SourceImage | null>(null)
  const [error, setError] = useState<string | null>(null)

  const articleQuery = useQuery({
    queryKey: ['article', articleId],
    queryFn: async () => {
      const response = await api.get<ApiResponse<Article>>(`/admin/articles/${articleId}`)
      return unwrapApiData(response.data)
    },
    enabled: Boolean(articleId),
  })

  const categoriesQuery = useQuery({
    queryKey: ['article-editor', 'categories'],
    queryFn: async () => {
      const response = await api.get<ApiResponse<Category[]>>('/admin/categories', { params: { page: 1, size: 100, active: true } })
      return unwrapApiData(response.data)
    },
  })

  const { control, register, reset, handleSubmit, watch, setValue, formState } = useForm<ArticleFormValues>({
    defaultValues: {
      title: '',
      slug: '',
      summary: '',
      content: '',
      categories: [],
      tagsText: '',
      flagsText: '',
      priority: 'medium',
      status: 'draft',
      needs_human_review: true,
      seo_title: '',
      seo_description: '',
    },
  })

  useEffect(() => {
    if (!articleQuery.data) {
      return
    }
    reset({
      title: articleQuery.data.title,
      slug: articleQuery.data.slug,
      summary: articleQuery.data.summary,
      content: articleQuery.data.content ?? '',
      categories: articleQuery.data.categories,
      tagsText: articleQuery.data.tags.join(', '),
      flagsText: articleQuery.data.flags.join(', '),
      priority: articleQuery.data.priority,
      status: articleQuery.data.status,
      needs_human_review: articleQuery.data.needs_human_review,
      seo_title: articleQuery.data.seo_title ?? '',
      seo_description: articleQuery.data.seo_description ?? '',
    })
  }, [articleQuery.data, reset])

  const saveMutation = useMutation({
    mutationFn: async (values: ArticleFormValues) => {
      setError(null)
      const response = await api.patch<ApiResponse<Article>>(`/admin/articles/${articleId}`, {
        title: values.title,
        slug: values.slug,
        summary: values.summary,
        content: values.content,
        categories: values.categories,
        tags: splitTextList(values.tagsText),
        flags: splitTextList(values.flagsText),
        priority: values.priority,
        status: values.status,
        needs_human_review: values.needs_human_review,
        seo_title: values.seo_title || null,
        seo_description: values.seo_description || null,
      })
      return unwrapApiData(response.data)
    },
    onSuccess: async (article) => {
      queryClient.setQueryData(['article', articleId], article)
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ['article', articleId] }),
        queryClient.invalidateQueries({ queryKey: ['review-queue'] }),
        queryClient.invalidateQueries({ queryKey: ['article-history', articleId] }),
      ])
    },
    onError: (mutationError) => {
      setError(getApiErrorMessage(mutationError, 'Unable to save article'))
    },
  })

  const actionMutation = useMutation({
    mutationFn: async (action: 'approve' | 'reject' | 'publish') => {
      const response = await api.post<ApiResponse<Article>>(`/admin/articles/${articleId}/${action}`)
      return unwrapApiData(response.data)
    },
    onSuccess: async (article, action) => {
      setError(null)
      queryClient.setQueryData(['article', articleId], article)
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ['article', articleId] }),
        queryClient.invalidateQueries({ queryKey: ['review-queue'] }),
        queryClient.invalidateQueries({ queryKey: ['article-history', articleId] }),
      ])
      // After a decision go straight back to the articles still waiting for approval.
      const done = { approve: 'Schválené', publish: 'Zverejnené', reject: 'Zamietnuté' }[action]
      navigate('/review?status=draft', { state: { notice: `${done}: ${article.title}` } })
    },
    onError: (mutationError) => {
      setError(getApiErrorMessage(mutationError, 'Unable to update article status'))
    },
  })

  const coverMutation = useMutation({
    mutationFn: async (imageId: string) => {
      setError(null)
      const response = await api.patch<ApiResponse<Article>>(`/admin/articles/${articleId}/cover-image`, {
        image_id: imageId,
      })
      return unwrapApiData(response.data)
    },
    onSuccess: async (updatedArticle) => {
      setPendingCoverImage(null)
      queryClient.setQueryData(['article', articleId], updatedArticle)
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ['article', articleId] }),
        queryClient.invalidateQueries({ queryKey: ['review-queue'] }),
        queryClient.invalidateQueries({ queryKey: ['article-history', articleId] }),
      ])
    },
    onError: (mutationError) => {
      setError(getApiErrorMessage(mutationError, 'Unable to update cover image'))
    },
  })

  const selectedCategories = watch('categories')
  const article = articleQuery.data
  const scoreEntries = useMemo(
    () => Object.entries(article?.scores ?? {}).filter(([, value]) => typeof value === 'number'),
    [article?.scores],
  )
  const vietnamRelevance = article?.scores.vietnam_relevance

  if (articleQuery.isLoading || categoriesQuery.isLoading) {
    return <Spinner />
  }

  if (articleQuery.isError || categoriesQuery.isError) {
    return (
      <div className="space-y-4">
        <Link className="inline-flex items-center gap-2 text-sm font-medium text-slate-500 hover:text-slate-900" to="/review">
          <ArrowLeft className="h-4 w-4" />
          Back to queue
        </Link>
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
          {getApiErrorMessage(articleQuery.error ?? categoriesQuery.error, 'Unable to load article editor data')}
        </div>
      </div>
    )
  }

  if (!article) {
    return <p className="text-sm text-rose-600">Article not found.</p>
  }

  const toggleCategory = (slug: string) => {
    const nextValues = selectedCategories.includes(slug)
      ? selectedCategories.filter((value) => value !== slug)
      : [...selectedCategories, slug]
    setValue('categories', nextValues)
  }

  return (
    <div className="space-y-6 pb-24 sm:pb-0">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Link className="inline-flex items-center gap-2 text-sm font-medium text-slate-500 hover:text-slate-900" to="/review">
            <ArrowLeft className="h-4 w-4" />
            Back to queue
          </Link>
          <h1 className="mt-3 break-words text-xl font-semibold text-slate-950 sm:text-3xl">{article.title}</h1>
          <p className="mt-1 text-sm text-slate-500">Edit generated content, metadata, and publishing state.</p>
        </div>
        <Button onClick={() => setHistoryOpen(true)} variant="ghost">
          <History className="mr-2 h-4 w-4" />
          History
        </Button>
      </div>

      <form
        className="grid min-w-0 gap-6 xl:grid-cols-[1.1fr,1fr] [&>*]:min-w-0"
        onSubmit={handleSubmit(async (values) => {
          await saveMutation.mutateAsync(values)
        })}
      >
        <section className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <Input label="Title" {...register('title', { required: true })} />
          <Input label="Slug" {...register('slug', { required: true })} />
          <Textarea label="Summary" rows={5} {...register('summary')} />

          <div>
            <p className="mb-2 text-sm font-medium text-slate-700">Categories</p>
            <div className="flex flex-wrap gap-2">
              {(categoriesQuery.data ?? []).map((category) => (
                <button
                  className={`rounded-full border px-3 py-1 text-sm transition ${
                    selectedCategories.includes(category.slug)
                      ? 'border-brand bg-blue-50 text-brand'
                      : 'border-slate-200 bg-white text-slate-600'
                  }`}
                  key={category.id}
                  onClick={() => toggleCategory(category.slug)}
                  type="button"
                >
                  {category.label_vi}
                </button>
              ))}
            </div>
          </div>

          <Input label="Tags (comma separated)" {...register('tagsText')} />
          <Input label="Flags (comma separated)" {...register('flagsText')} />

          <div className="grid gap-4 md:grid-cols-2">
            <label className="flex flex-col gap-2 text-sm font-medium text-slate-700">
              <span>Priority</span>
              <select className="rounded-lg border border-slate-200 px-3 py-2" {...register('priority')}>
                <option value="low">low</option>
                <option value="medium">medium</option>
                <option value="high">high</option>
                <option value="hot_news">hot_news</option>
              </select>
            </label>
            <label className="flex flex-col gap-2 text-sm font-medium text-slate-700">
              <span>Status</span>
              <select className="rounded-lg border border-slate-200 px-3 py-2" {...register('status')}>
                <option value="draft">draft</option>
                <option value="approved">approved</option>
                <option value="rejected">rejected</option>
                <option value="published">published</option>
              </select>
            </label>
          </div>

          <label className="flex items-center gap-3 rounded-xl border border-slate-200 px-4 py-3 text-sm font-medium text-slate-700">
            <input type="checkbox" {...register('needs_human_review')} />
            Needs human review
          </label>

          <Input label="SEO title" {...register('seo_title')} />
          <Textarea label="SEO description" rows={3} {...register('seo_description')} />

          <div>
            <p className="mb-2 text-sm font-medium text-slate-700">Article images</p>
            {article.source_images.length ? (
              <div className="grid grid-cols-2 gap-3">
                {article.source_images.map((image) => (
                  <figure className="relative overflow-hidden rounded-xl border border-slate-200" key={image.id}>
                    <img alt={image.alt_text || article.title} className="h-36 w-full object-cover" src={resolveApiUrl(image.public_url)} />
                    <button
                      aria-label={image.is_cover ? 'Current cover image' : 'Set as cover image'}
                      className={`absolute right-2 top-2 rounded-full border p-2 shadow-sm transition ${
                        image.is_cover
                          ? 'border-amber-300 bg-amber-100 text-amber-500'
                          : 'border-white/80 bg-white/90 text-slate-500 hover:text-amber-500'
                      }`}
                      disabled={image.is_cover || coverMutation.isPending}
                      onClick={() => setPendingCoverImage(image)}
                      title={image.is_cover ? 'Current cover image' : 'Set as cover image'}
                      type="button"
                    >
                      <Star className="h-5 w-5" fill={image.is_cover ? 'currentColor' : 'none'} />
                    </button>
                    <figcaption className="px-3 py-2 text-xs text-slate-500">
                      {image.is_cover ? 'Cover · ' : ''}
                      {image.image_origin === 'generated' ? 'Gemini-generated · ' : 'Source-provided · '}
                      {image.width}×{image.height}
                    </figcaption>
                  </figure>
                ))}
              </div>
            ) : (
              <p className="text-sm text-slate-500">No valid article images were found.</p>
            )}
          </div>

          {Object.keys(article.images_generated ?? {}).length ? (
            <Textarea
              label="Historical generated images JSON"
              readOnly
              rows={6}
              value={JSON.stringify(article.images_generated, null, 2)}
            />
          ) : null}
        </section>

        <section className="space-y-4">
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <p className="mb-3 text-sm font-medium text-slate-700">Body</p>
            <Controller control={control} name="content" render={({ field }) => <MarkdownEditor onChange={field.onChange} value={field.value ?? ''} />} />
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-lg font-semibold text-slate-950">Recommendation</h2>
              <Badge tone={article.recommendation_publish === 'publish' ? 'success' : article.recommendation_publish === 'review' ? 'warning' : 'neutral'}>
                {article.recommendation_publish ?? '—'}
              </Badge>
            </div>
            <div className="mt-4 space-y-4 text-sm">
              <RecommendationField label="What happened" value={article.recommendation_what_happened} />
              <RecommendationField label="Impact for Vietnamese people in Slovakia" value={article.recommendation_impact} />
              <RecommendationField label="Reason" value={article.recommendation_reason} />
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-lg font-semibold text-slate-950">Context</h2>
            <div className="mt-4 space-y-3">
              <div>
                <p className="text-xs uppercase tracking-wide text-slate-400">Source article IDs</p>
                <div className="mt-2 flex flex-wrap gap-2">
                  {article.raw_article_ids.map((id) => (
                    <Badge key={id}>{id}</Badge>
                  ))}
                </div>
              </div>
              <div>
                <p className="text-xs uppercase tracking-wide text-slate-400">Scores</p>
                <div className="mt-2 rounded-xl border border-blue-100 bg-blue-50 px-3 py-2">
                  <p className="text-xs uppercase tracking-wide text-blue-500">vietnam_relevance</p>
                  <p className="mt-1 text-xl font-semibold text-blue-900">{formatNumber(vietnamRelevance)}</p>
                </div>
                <div className="mt-2 grid grid-cols-2 gap-3">
                  {scoreEntries.map(([key, value]) => (
                    <div className="rounded-xl bg-slate-50 px-3 py-2" key={key}>
                      <p className="text-xs uppercase tracking-wide text-slate-400">{key}</p>
                      <p className="mt-1 font-semibold text-slate-900">{formatNumber(value)}</p>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Phone: fixed full-width bar at the bottom, Approve first and large enough to tap.
            Desktop: unchanged sticky card. */}
        <div className="fixed inset-x-0 bottom-0 z-30 flex flex-col gap-2 border-t border-slate-200 bg-white px-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] pt-3 shadow-[0_-4px_16px_rgba(15,23,42,0.08)] sm:sticky sm:bottom-4 sm:col-span-full sm:flex-row sm:flex-wrap sm:items-center sm:justify-between sm:gap-3 sm:rounded-2xl sm:border sm:px-5 sm:py-4 sm:shadow-lg">
          <div className="flex items-center justify-between gap-2 sm:block">
            <p className="text-xs font-medium text-slate-900 sm:text-sm">{formState.isDirty ? 'Unsaved changes' : 'All changes saved'}</p>
            {error ? <p className="text-xs text-rose-600 sm:text-sm">{error}</p> : null}
          </div>
          <div className="grid grid-cols-3 gap-2 sm:flex sm:flex-wrap sm:gap-3">
            <Button
              className="order-1 sm:order-2"
              disabled={actionMutation.isPending || formState.isDirty}
              onClick={() => actionMutation.mutate('approve')}
              title={formState.isDirty ? 'Save changes first' : undefined}
              type="button"
            >
              Approve
            </Button>
            <Button className="order-2 sm:order-1" disabled={saveMutation.isPending} type="submit" variant="secondary">
              {saveMutation.isPending ? 'Saving...' : 'Save'}
            </Button>
            <Button className="order-3" disabled={actionMutation.isPending} onClick={() => actionMutation.mutate('reject')} type="button" variant="danger">
              Reject
            </Button>
            <Button className="order-4 hidden sm:inline-flex" disabled={actionMutation.isPending} onClick={() => actionMutation.mutate('publish')} type="button" variant="ghost">
              Publish
            </Button>
            <Button className="order-5 hidden sm:inline-flex" onClick={() => navigate('/review')} type="button" variant="ghost">
              Close
            </Button>
          </div>
        </div>
      </form>

      <ArticleHistoryDrawer articleId={articleId} onClose={() => setHistoryOpen(false)} open={isHistoryOpen} />
      <Modal
        onClose={() => {
          if (!coverMutation.isPending) {
            setPendingCoverImage(null)
          }
        }}
        open={Boolean(pendingCoverImage)}
        title="Replace cover photo"
      >
        <div className="space-y-5">
          <p className="text-sm text-slate-700">Do you want to replace the current cover photo with this photo?</p>
          {pendingCoverImage ? (
            <img
              alt={pendingCoverImage.alt_text || article.title}
              className="max-h-72 w-full rounded-xl object-cover"
              src={resolveApiUrl(pendingCoverImage.public_url)}
            />
          ) : null}
          <div className="flex justify-end gap-3">
            <Button disabled={coverMutation.isPending} onClick={() => setPendingCoverImage(null)} type="button" variant="ghost">
              No
            </Button>
            <Button
              disabled={coverMutation.isPending || !pendingCoverImage}
              onClick={() => {
                if (pendingCoverImage) {
                  coverMutation.mutate(pendingCoverImage.id)
                }
              }}
              type="button"
            >
              {coverMutation.isPending ? 'Updating...' : 'Yes'}
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  )
}

function RecommendationField({ label, value }: { label: string; value?: string | null }) {
  return (
    <div>
      <p className="text-xs uppercase tracking-wide text-slate-400">{label}</p>
      <p className="mt-1 whitespace-pre-wrap text-slate-700">{value || '—'}</p>
    </div>
  )
}

function splitTextList(value: string): string[] {
  return value
    .split(',')
    .map((item) => item.trim())
    .filter(Boolean)
}
