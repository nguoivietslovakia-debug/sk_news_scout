export type UserRole = 'admin' | 'editor' | 'viewer'
export type ProcessedStatus = 'draft' | 'approved' | 'rejected' | 'published'
export type Priority = 'low' | 'medium' | 'high' | 'hot_news'
export type SourceType = 'rss' | 'sitemap' | 'listing_page'
export type CrawlFrequency = 'daily' | 'weekly' | 'monthly_first_weekday'
export type RawRoutingDecision = 'reject' | 'archive' | 'human_review' | 'generate_draft'
export type Weekday =
  | 'monday'
  | 'tuesday'
  | 'wednesday'
  | 'thursday'
  | 'friday'
  | 'saturday'
  | 'sunday'

export interface PaginationMeta {
  page: number
  size: number
  total: number
}

export interface ApiResponse<T> {
  success: boolean
  message: string
  data: T
  meta?: PaginationMeta
}

export interface AuthUser {
  id: string
  email: string
  role: UserRole
  active?: boolean
  created_at?: string
  updated_at?: string
}

export interface AuthTokens {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
  user: AuthUser
}

export interface Source {
  id: string
  name: string
  url: string
  source_type: SourceType
  default_category: string
  language: string
  crawl_frequency: CrawlFrequency
  crawl_weekday: Weekday | null
  trust_score: number
  active: boolean
  config?: {
    include_pattern?: string
    exclude_pattern?: string
    link_selector?: string
    max_items?: number
    max_age_days?: number
    images_allowed?: boolean
    image_credit?: string
  }
  created_at: string
  last_crawled_at: string | null
}

export interface Category {
  id: string
  slug: string
  label_vi: string
  navigation_group: string
  active: boolean
  created_at: string
  updated_at: string
}

export interface Article {
  id: string
  raw_article_ids: string[]
  language: string
  title: string
  summary: string
  content: string
  images_generated: Record<string, unknown>
  source_images: SourceImage[]
  categories: string[]
  tags: string[]
  priority: Priority
  needs_human_review: boolean
  status: ProcessedStatus
  slug: string
  scores: Record<string, number>
  seo_title: string | null
  seo_description: string | null
  flags: string[]
  created_at: string
  published_at: string | null
  recommendation_what_happened?: string | null
  recommendation_impact?: string | null
  recommendation_publish?: string | null
  recommendation_reason?: string | null
}

export interface SourceImage {
  id: string
  original_url: string
  resolved_url: string
  local_path: string
  public_url: string
  mime_type: string
  file_size: number
  width: number
  height: number
  alt_text: string
  caption: string
  position: number
  is_cover: boolean
  raw_article_id?: string
  generated_image_id?: string
  image_origin?: 'source' | 'generated'
}

export interface UserRecord {
  id: string
  email: string
  role: UserRole
  active: boolean
  created_at: string
  updated_at: string
}

export interface AuditLog {
  id: string
  processed_article_id: string | null
  actor_user_id: string | null
  actor_email: string | null
  action: string
  metadata: Record<string, unknown>
  created_at: string
}

export interface LlmUsageRow {
  id: string
  processed_article_id: string | null
  model: string
  prompt_hash: string
  prompt_tokens: number
  completion_tokens: number
  cost_usd: number
  correlation_id: string
  operations: string[]
  status: string
  pricing_status: string
  step_count: number
  created_at: string
  updated_at: string
}

export interface LlmUsageDetail extends LlmUsageRow {
  usage_details: Array<{
    attempt_id: string
    operation: string
    provider: string
    status: string
    prompt_hash: string
    prompt_tokens: number
    completion_tokens: number
    token_details: Record<string, number>
    cost_usd: string
    pricing_status: string
    provider_response_id: string | null
    error_type: string | null
    started_at: string
    finished_at: string | null
  }>
}

export interface BudgetSummary {
  month: string
  budget_limit_usd: number
  spent_usd: number
  remaining_usd: number
  usage_count: number
}

export interface CrawlRun {
  id: string
  started_at: string
  finished_at: string | null
  status: string
  triggered_by: string
  stats: Record<string, number | string | boolean | null>
  error_message: string | null
  created_at: string
}

export interface RawArticle {
  id: string
  source_id: string
  source_name: string
  original_url: string
  title_original: string
  source_categories: string[]
  source_tags: string[]
  source_images: SourceImage[]
  language: string
  published_at: string | null
  fetched_at: string
  crawl_run_id: string | null
  routing_decision: RawRoutingDecision | null
  routing_score: number | null
  routing_score_payload: Record<string, number> | null
  rewrite_failure_reason: string | null
}

export interface RawArticleRunGroup {
  crawl_run_id: string | null
  started_at: string | null
  finished_at: string | null
  status: string | null
  total_count: number
  articles: RawArticle[]
}

export interface SourceRawArticleGroups {
  source_id: string
  source_name: string
  groups: RawArticleRunGroup[]
}
