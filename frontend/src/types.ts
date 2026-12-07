export type Action = 'scan' | 'rewrite' | 'rewrite_scan' | 'review_scan'
export type ReviewProvider = 'openai' | 'anthropic'
export interface ReviewCatalog {
  providers: Record<ReviewProvider, { configured: boolean; models: string[] }>
}
export interface FrontierReview {
  provider: ReviewProvider
  model: string
  status?: string
  source_version_id: string
  original_version_id: string
  edits: { before: string; after: string; reason: string; evidence: string }[]
  issues: { claim: string; reason: string }[]
  previous_scan_id?: string
  corrected_scan_id?: string
  previous_label?: string
  corrected_label?: string
  quality_blockers?: string[]
  verified: boolean
  calls: Record<string, unknown>[]
}
export interface Scan {
  id: string
  version_id: string
  text_sha256: string
  model_selector: string
  provider_version?: string
  label: string
  ai_fraction: number | null
  word_count: number
  estimated_cents: number
  cached: boolean
  created_at: string
  raw_response: Record<string, unknown>
}
export interface Version {
  id: string
  document_id: string
  kind: 'original' | 'edit' | 'rewrite' | 'plain'
  requires_plain_text?: boolean
  parent_id?: string
  html: string
  text: string
  text_sha256: string
  word_count: number
  created_at: string
  provenance: Record<string, unknown>
  quality: {
    warnings: string[]
    missing_literals: string[]
    blockers?: string[]
    added_literals?: string[]
  }
  scans: Scan[]
}
export interface DocumentRecord {
  id: string
  title: string
  created_at: string
  original_filename?: string
  original_download_url?: string
  warnings: string[]
  versions: Version[]
}
export interface DocumentSummary {
  id: string
  title: string
  created_at: string
  updated_at: string
  word_count: number
  version_count: number
}
export interface WriterSettings {
  provider: 'mlx' | 'openai_compatible'
  model_path?: string
  python_path?: string
  base_url?: string
  model_name?: string
}
export interface Bootstrap {
  frontier_review?: ReviewCatalog
  name: string
  version: string
  pangram: { configured: boolean; models: string[]; balance: null | Record<string, unknown> }
  writer: {
    provider: string
    available: boolean
    status: string
    model_name: string
    model_path?: string
    license_notice?: string
    download_bytes?: number
    max_input_words: number
    platform_supported?: boolean
    can_install?: boolean
  }
  settings: WriterSettings
}
export interface JobRequest {
  review_provider?: ReviewProvider
  review_model?: string
  document_id: string
  version_id: string
  action: Action
  scan_original: boolean
  max_attempts: number
  budget_cents: number
  model_selector: string
}
export interface Preview {
  preview_id: string
  working_version_id?: string
  source_normalized?: boolean
  source_words: number
  estimated_cents: number
  reserve_cents: number
  max_scans: number
  budget_limited?: boolean
  max_attempts: number
  notes: string[]
  cached: boolean
  model_selector: string
  writer_cost_note: string
}
export type JobStatus =
  'queued' | 'running' | 'completed' | 'failed' | 'cancelled' | 'uncertain' | 'interrupted'
export interface Job {
  id: string
  document_id: string
  source_version_id: string
  action: Action
  status: JobStatus
  phase: string
  message: string
  created_at: string
  updated_at: string
  attempt: number
  max_attempts: number
  spent_cents: number
  reserved_cents: number
  reviewed_version_id?: string
  frontier_review?: FrontierReview
  best_version_id?: string
  result_version_ids: string[]
  events: { time: string; message: string }[]
  error?: string
  stop_reason?: string
  can_retrieve_result?: boolean
  pending_scans?: { state: string; task_id?: string; reserved_cents?: number }[]
}
export interface DesktopBridge {
  bootstrap: () => Promise<{ baseUrl: string; token: string }>
  saveCredentials?: (credentials: {
    pangram_key?: string
    writer_key?: string
    writer_base_url?: string
  }) => Promise<{ message?: string; connected?: boolean; remembered?: boolean } | void>
  credentialsStatus?: () => Promise<{
    available: boolean
    saved: { pangram_key: boolean; writer_key: boolean }
    message?: string
  }>
  restoreCredentials?: () => Promise<unknown>
  forgetCredentials?: () => Promise<void>
  openExternal?: (url: string) => Promise<unknown>
}
declare global {
  interface Window {
    proseDesktop?: DesktopBridge
  }
}

export interface ModelInstall {
  status: string
  id?: string
  phase?: string
  progress?: number | null
  downloaded_bytes?: number
  total_bytes?: number
  error?: string
  model_path?: string
}
