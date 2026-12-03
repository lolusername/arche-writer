<script setup lang="ts">
import { computed, defineAsyncComponent, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import DOMPurify from 'dompurify'
import { diffWordsWithSpace } from 'diff'
import { LoaderCircle, X } from '@lucide/vue'
import ModelDownload from './components/ModelDownload.vue'
import FrontierReviewSetup from './components/FrontierReviewSetup.vue'
import FrontierReviewResult from './components/FrontierReviewResult.vue'
const RichEditor = defineAsyncComponent(() => import('./components/RichEditor.vue'))
import {
  APIError,
  download,
  hasLaunchToken,
  initializeTransport,
  json,
  request,
  setLaunchToken,
} from './api'
import {
  activeJob,
  labelClass,
  money,
  previewApproval,
  relativeDate,
  validScan,
  versionName,
  words,
} from './domain'
import type {
  Action,
  Bootstrap,
  DocumentRecord,
  DocumentSummary,
  FrontierReview,
  Job,
  JobRequest,
  ModelInstall,
  Preview,
  Version,
  WriterSettings,
} from './types'

const boot = ref<Bootstrap | null>(null),
  documents = ref<DocumentSummary[]>([]),
  current = ref<DocumentRecord | null>(null),
  selectedId = ref(''),
  candidateId = ref('')
const html = ref(''),
  loadedHtml = ref(''),
  plain = ref(''),
  title = ref('Untitled document'),
  busy = ref(false),
  loading = ref(true),
  error = ref(''),
  notice = ref(''),
  search = ref(''),
  sidebarOpen = ref(false)
const selected = computed(() => current.value?.versions.find((v) => v.id === selectedId.value))
const candidate = computed(() => current.value?.versions.find((v) => v.id === candidateId.value))
const dirty = computed(() =>
  selected.value ? html.value !== loadedHtml.value : Boolean(plain.value.trim()),
)
const wordCount = computed(() => words(plain.value))
const filteredDocuments = computed(() =>
  documents.value.filter((d) => d.title.toLowerCase().includes(search.value.toLowerCase())),
)
const jobs = ref<Job[]>([]),
  latestJob = computed(() => jobs.value.find((j) => j.document_id === current.value?.id)),
  running = computed(() => jobs.value.some(activeJob))
const generatedOriginal = computed(() =>
  current.value?.versions.find(
    (v) => v.kind === 'original' && v.provenance?.origin === 'provider_generated',
  ),
)
const currentRunning = computed(() =>
  jobs.value.find((j) => j.document_id === current.value?.id && activeJob(j)),
)
const inspector = ref<'draft' | 'compare' | 'results' | 'history'>('draft'),
  inspectId = ref('')
const inspected = computed(
  () =>
    current.value?.versions.find((v) => v.id === inspectId.value) ||
    candidate.value ||
    selected.value,
)
const reviewTarget = ref<Version | null>(null)
const reviewScan = (version: Version | null | undefined) =>
  validScan(version || undefined, 'pangram-4')
const targetScan = computed(() => reviewScan(reviewTarget.value))
const displayedReview = computed((): FrontierReview | undefined => {
  const v = inspected.value
  if (!v) return
  return (
    jobs.value.find(
      (j) =>
        j.action === 'review_scan' &&
        j.document_id === v.document_id &&
        j.reviewed_version_id === v.id &&
        j.frontier_review,
    )?.frontier_review || (v.provenance.frontier_review as FrontierReview | undefined)
  )
})
const scan = computed(() => {
  const version = inspected.value,
    review = displayedReview.value
  if (!review) return validScan(version)
  const unchanged = version?.id === review.source_version_id
  if (
    !unchanged &&
    !review.corrected_scan_id &&
    (!review.verified || review.status === 'needs_attention')
  )
    return undefined
  return validScan(
    version,
    'pangram-4',
    review.corrected_scan_id || (unchanged ? review.previous_scan_id : undefined),
  )
})
const humanFraction = computed(() => {
  const value = scan.value?.raw_response.fraction_human
  return typeof value === 'number' && Number.isFinite(value) && value >= 0 && value <= 1
    ? value
    : null
})
const reviewParent = computed(() =>
  current.value?.versions.find((v) => v.id === displayedReview.value?.source_version_id),
)
function reviewedResult(doc: DocumentRecord, job: Job | undefined) {
  return job?.action === 'review_scan'
    ? doc.versions.find((v) => v.id === job.reviewed_version_id)
    : undefined
}
function openReview(version: Version) {
  modalReturnFocus = document.activeElement as HTMLElement
  reviewTarget.value = version
}
function showReviewPreview(body: JobRequest, estimate: Preview) {
  previewError.value = ''
  approvalKey.value = crypto.randomUUID()
  previewRequest.value = body
  preview.value = estimate
}
async function setupReviewPangram() {
  reviewTarget.value = null
  if (action.value === 'rewrite') action.value = 'scan'
  keyOpen.value = true
  setupRequested.value = true
  await nextTick()
  document.getElementById('connection-title')?.scrollIntoView({ block: 'center' })
  document.querySelector<HTMLElement>('.connection-section input[type=password]')?.focus()
}
const rewriteSource = computed(
  () => current.value?.versions.find((v) => v.id === candidate.value?.parent_id) || selected.value,
)
const changes = computed(() =>
  diffWordsWithSpace(rewriteSource.value?.text || '', candidate.value?.text || ''),
)
const actions = [
  {
    value: 'rewrite_scan',
    name: 'Rewrite until Human',
    description: 'Hemmingway rewrites your text and Pangram checks each draft.',
  },
  { value: 'scan', name: 'Check', description: 'See how Pangram labels your text.' },
  { value: 'rewrite', name: 'Rewrite', description: 'Get one new draft without a Pangram check.' },
] as const
const action = ref<Action>('rewrite_scan'),
  scanOriginal = ref(true),
  attempts = ref(5),
  budget = ref('2.00'),
  detectorModel = ref(''),
  advanced = ref(false),
  actionOptionsOpen = ref(false),
  setupRequested = ref(false)
const showSetup = computed(() => Boolean(plain.value.trim()) || setupRequested.value)
const preview = ref<Preview | null>(null),
  previewRequest = ref<JobRequest | null>(null),
  approvalKey = ref(''),
  previewError = ref(''),
  submitting = ref(false)
const keyOpen = ref(false),
  showKey = ref(false)
const settingsOpen = ref(false),
  pangramKey = ref(''),
  writerKey = ref(''),
  rememberKey = ref(false),
  vaultAvailable = ref(false),
  settingsBusy = ref(false),
  settingsError = ref(''),
  settingsNotice = ref('')
const writerSettings = ref<WriterSettings>({
    provider: 'mlx',
    model_path: '',
    python_path: '',
    base_url: '',
    model_name: '',
  }),
  writerMethod = ref<'local' | 'online' | 'custom'>('local'),
  licenseAccepted = ref(false),
  localDownloadOpen = ref(false),
  install = ref<ModelInstall | null>(null),
  installerBusy = ref(false),
  installerError = ref(''),
  onlineSetupOnly = ref(false),
  replaceOnlineKey = ref(false),
  rememberHemmingway = ref(false)
const tokenInput = ref(''),
  tokenNeeded = ref(false),
  fileInput = ref<HTMLInputElement | null>(null),
  dragging = ref(false)
let poll: ReturnType<typeof setInterval> | undefined
let polling = false
let lastJobChange = ''
const clean = (value: string) =>
  DOMPurify.sanitize(value, {
    ADD_ATTR: ['target'],
    FORBID_TAGS: ['style', 'script', 'iframe', 'object', 'embed', 'form', 'input', 'img'],
  })
const canRememberHemmingway = computed(
  () => vaultAvailable.value && Boolean(window.proseDesktop?.saveCredentials),
)
const HEMMINGWAY_ENDPOINT = 'https://hemmingway.io/v1'
const HEMMINGWAY_MODEL = 'hemmingway-1.5'
const installActive = computed(
  () =>
    !!install.value &&
    ['queued', 'running', 'downloading', 'verifying', 'installing'].includes(install.value.status),
)
const usesHemmingwayAPI = computed(
  () =>
    boot.value?.settings.provider === 'openai_compatible' &&
    boot.value.settings.base_url?.replace(/\/+$/, '') === HEMMINGWAY_ENDPOINT &&
    boot.value.settings.model_name === HEMMINGWAY_MODEL,
)
const localSupported = computed(
  () => !!(boot.value?.writer.platform_supported || boot.value?.writer.can_install),
)
const onlineKeyReady = computed(
  () => usesHemmingwayAPI.value && boot.value?.writer.available && !replaceOnlineKey.value,
)
const writerSettingsChanged = computed(() => {
  const saved = boot.value?.settings
  const draft = writerSettings.value
  if (!saved || saved.provider !== draft.provider) return true
  const fields =
    draft.provider === 'mlx'
      ? (['model_path', 'python_path'] as const)
      : (['base_url', 'model_name'] as const)
  return fields.some((field) => (draft[field] || '') !== (saved[field] || ''))
})
const wantsRewrite = computed(() => action.value === 'rewrite' || action.value === 'rewrite_scan')
const wantsScan = computed(() => action.value === 'scan' || action.value === 'rewrite_scan')
const writerMissing = computed(() => wantsRewrite.value && !boot.value?.writer.available)
const writerDestination = computed(() => {
  if (boot.value?.writer.provider === 'mlx')
    return 'Hemmingway rewrites on this device with no writing fee.'
  if (usesHemmingwayAPI.value)
    return 'Your text goes to Hemmingway online. Hemmingway bills for writing separately from any Pangram scans.'
  const endpoint = boot.value?.settings.base_url
  const name = endpoint ? new URL(endpoint).host : 'your configured writing service'
  return `Your text goes to ${name} for rewriting. That service may charge for writing separately from any Pangram scans.`
})
const blockedSourceScan = computed(
  () =>
    !dirty.value &&
    !!selected.value?.quality?.blockers?.length &&
    (action.value === 'scan' || (action.value === 'rewrite_scan' && scanOriginal.value)),
)
const rewriteTooLong = computed(() => wantsRewrite.value && wordCount.value > 6000)
const needsKey = computed(() => wantsScan.value && !boot.value?.pangram.configured)
const unsupportedPricing = computed(
  () => wantsScan.value && boot.value?.pangram.configured && detectorModel.value !== 'pangram-4',
)
const setupComplete = computed(() => !!boot.value && !needsKey.value && !writerMissing.value)
const actionTitle = computed(() =>
  action.value === 'scan'
    ? 'Check with Pangram'
    : action.value === 'rewrite'
      ? 'Rewrite once'
      : 'Rewrite until Human',
)
const resultVisible = computed(() =>
  Boolean(
    candidate.value || latestJob.value || current.value?.versions.some((v) => v.scans.length),
  ),
)
const pretty = (value: unknown) => JSON.stringify(value, null, 2)
const windowResults = computed(() => {
  const raw = scan.value?.raw_response
  if (!raw) return []
  const value = raw.windows
  return Array.isArray(value) ? (value as Record<string, unknown>[]) : []
})
const balance = computed(() => {
  const value = boot.value?.pangram.balance?.available_balance_usd
  return value === undefined ? '' : `$${Number(value).toFixed(2)} at last connection check`
})
function fail(e: unknown) {
  error.value = e instanceof Error ? e.message : String(e)
}
function note(text: string) {
  notice.value = text
  setTimeout(() => {
    if (notice.value === text) notice.value = ''
  }, 5000)
}
async function loadBootstrap(preserveWriterDraft = false) {
  boot.value = await request<Bootstrap>('/api/bootstrap')
  if (!preserveWriterDraft) writerSettings.value = { ...boot.value.settings }
  if (!detectorModel.value || !boot.value.pangram.models.includes(detectorModel.value))
    detectorModel.value = boot.value.pangram.models.find((model) => model === 'pangram-4') || ''
}
async function refreshDocuments() {
  documents.value = await request<DocumentSummary[]>('/api/documents')
}
async function refreshRememberOption(showNotice = false) {
  if (!window.proseDesktop?.credentialsStatus) return
  try {
    const status = await window.proseDesktop.credentialsStatus()
    vaultAvailable.value = status.available
    if (showNotice && settingsOpen.value && status.message) settingsError.value = status.message
  } catch {
    vaultAvailable.value = false
  }
}
async function connect() {
  loading.value = true
  error.value = ''
  try {
    if (tokenInput.value) setLaunchToken(tokenInput.value)
    tokenInput.value = ''
    await loadBootstrap()
    tokenNeeded.value = false
    await Promise.all([refreshDocuments(), refreshJobs(), readModelInstall()])
    void refreshRememberOption()
  } catch (e) {
    fail(e)
    tokenNeeded.value =
      (e instanceof APIError && e.status === 401) ||
      !hasLaunchToken() ||
      String(e).toLowerCase().includes('unauthorized') ||
      String(e).toLowerCase().includes('token')
  } finally {
    loading.value = false
  }
}
function editorLoaded(normalized: string) {
  loadedHtml.value = normalized
  html.value = normalized
}
function bestResult(doc: DocumentRecord, job: Job | undefined) {
  if (!job?.best_version_id) return undefined
  const best = doc.versions.find((v) => v.id === job.best_version_id)
  return validScan(best) ? best : undefined
}
function applyDocument(doc: DocumentRecord, versionId?: string) {
  current.value = doc
  title.value = doc.title
  const source = doc.versions.find((v) => v.id === versionId) || doc.versions[0]
  selectedId.value = source?.id || ''
  html.value = source?.html || ''
  loadedHtml.value = html.value
  plain.value = source?.text || ''
  const drafts = doc.versions.filter((v) => v.kind === 'rewrite')
  const best = reviewedResult(doc, latestJob.value) || bestResult(doc, latestJob.value)
  candidateId.value = (best?.kind === 'rewrite' ? best.id : drafts.at(-1)?.id) || ''
  inspectId.value =
    best?.id ||
    candidateId.value ||
    (source?.scans.length ? source.id : doc.versions.filter((v) => validScan(v)).at(-1)?.id) ||
    selectedId.value
}
async function saveCurrent(): Promise<Version | null> {
  if (!plain.value.trim()) throw new Error('Add some text before continuing.')
  if (!current.value) {
    const doc = await request<DocumentRecord>(
      '/api/documents',
      json('POST', { title: title.value.trim() || 'Untitled document', html: html.value }),
    )
    applyDocument(doc)
    await refreshDocuments()
    return selected.value || null
  }
  if (!dirty.value) return selected.value || null
  const v = await request<Version>(
    `/api/documents/${current.value.id}/versions`,
    json('POST', { html: html.value }),
  )
  const doc = await request<DocumentRecord>(`/api/documents/${current.value.id}`)
  applyDocument(doc, v.id)
  await refreshDocuments()
  return v
}
async function save() {
  busy.value = true
  error.value = ''
  try {
    await saveCurrent()
    note('Saved. Your original is preserved.')
  } catch (e) {
    fail(e)
  } finally {
    busy.value = false
  }
}
async function openDocument(id: string) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    if (dirty.value && plain.value.trim()) await saveCurrent()
    applyDocument(await request<DocumentRecord>(`/api/documents/${id}`))
    inspector.value =
      reviewedResult(current.value!, latestJob.value) || scan.value ? 'results' : 'draft'
    sidebarOpen.value = false
    if (resultVisible.value) {
      await nextTick()
      const heading = document.getElementById('results-title')
      heading?.focus({ preventScroll: true })
      heading?.scrollIntoView({ block: 'start' })
    }
  } catch (e) {
    fail(e)
  } finally {
    busy.value = false
  }
}
async function newDocument() {
  busy.value = true
  error.value = ''
  try {
    if (dirty.value && plain.value.trim()) await saveCurrent()
    current.value = null
    selectedId.value = ''
    candidateId.value = ''
    inspectId.value = ''
    html.value = ''
    loadedHtml.value = ''
    plain.value = ''
    title.value = 'Untitled document'
    action.value = 'rewrite_scan'
    advanced.value = false
    actionOptionsOpen.value = false
    setupRequested.value = false
    inspector.value = 'draft'
    sidebarOpen.value = false
  } catch (e) {
    fail(e)
  } finally {
    busy.value = false
  }
}
async function selectVersion(id: string) {
  if (!current.value || busy.value) return
  busy.value = true
  error.value = ''
  try {
    if (dirty.value && plain.value.trim()) await saveCurrent()
    const v = current.value.versions.find((v) => v.id === id)
    if (v) {
      selectedId.value = v.id
      html.value = v.html
      loadedHtml.value = v.html
      plain.value = v.text
      inspectId.value = v.id
    }
  } catch (e) {
    fail(e)
  } finally {
    busy.value = false
  }
}
async function importFile(file?: File) {
  dragging.value = false
  if (!file) return
  if (!/\.(txt|md|docx|pdf)$/i.test(file.name)) {
    error.value = 'Choose a TXT, Markdown, DOCX, or text-based PDF file.'
    return
  }
  if (file.size > 20 * 1024 * 1024) {
    error.value = 'This file is larger than the 20 MB import limit.'
    return
  }
  busy.value = true
  error.value = ''
  try {
    if (dirty.value && plain.value.trim()) await saveCurrent()
    const body = new FormData()
    body.append('file', file)
    applyDocument(await request<DocumentRecord>('/api/imports', { method: 'POST', body }))
    await refreshDocuments()
    note('Imported. Review the extracted text before running a workflow.')
  } catch (e) {
    fail(e)
  } finally {
    busy.value = false
    if (fileInput.value) fileInput.value.value = ''
  }
}
async function exportVersion(format: string, versionId?: string) {
  busy.value = true
  error.value = ''
  try {
    const v = versionId
      ? current.value?.versions.find((v) => v.id === versionId)
      : await saveCurrent()
    if (v) await download(`/api/versions/${v.id}/export?format=${format}`, `document.${format}`)
  } catch (e) {
    fail(e)
  } finally {
    busy.value = false
  }
}
function navigateResultTabs(event: KeyboardEvent) {
  const tabs = Array.from(
    (event.currentTarget as HTMLElement).querySelectorAll<HTMLButtonElement>('[role="tab"]'),
  )
  const currentIndex = tabs.indexOf(event.target as HTMLButtonElement)
  if (currentIndex < 0) return
  const next = {
    ArrowRight: (currentIndex + 1) % tabs.length,
    ArrowLeft: (currentIndex + tabs.length - 1) % tabs.length,
    Home: 0,
    End: tabs.length - 1,
  }[event.key]
  if (next === undefined) return
  event.preventDefault()
  tabs[next].click()
  tabs[next].focus()
}
function compareRewrite(id: string) {
  candidateId.value = id
  inspector.value = 'compare'
}
async function selectForScan(id: string) {
  await selectVersion(id)
  action.value = 'scan'
}
async function exportSelection(event: Event) {
  const input = event.target as HTMLSelectElement
  await exportVersion(input.value)
  input.value = ''
}
async function originalDownload() {
  if (!current.value) return
  try {
    await download(
      `/api/documents/${current.value.id}/original`,
      current.value.original_filename || 'original.txt',
    )
  } catch (e) {
    fail(e)
  }
}
async function makePreview() {
  modalReturnFocus = document.activeElement as HTMLElement
  previewError.value = ''
  busy.value = true
  error.value = ''
  try {
    if (needsKey.value) throw Error('Connect your Pangram account before checking text.')
    if (writerMissing.value) throw Error('Choose where to rewrite your text before continuing.')
    if (unsupportedPricing.value)
      throw Error(
        'A safe cost preview is only available for Pangram 4. Choose pangram-4 in More options, or reconnect a key with access to that model.',
      )
    if (blockedSourceScan.value)
      throw Error(
        'This saved version has unresolved review flags. Correct the flagged issues and save a new version before scanning it.',
      )
    if (rewriteTooLong.value)
      throw Error(
        'Rewrites support up to 6,000 words at a time. Save a shorter section as a new document. Your full original stays in the library.',
      )
    const source = await saveCurrent()
    if (!source || !current.value) return
    const cap = Math.round(Number(budget.value) * 100)
    if (!Number.isFinite(cap) || cap < 0) throw new Error('Enter a valid scan budget.')
    const body: JobRequest = {
      document_id: current.value.id,
      version_id: source.id,
      action: action.value,
      scan_original: action.value === 'rewrite_scan' && scanOriginal.value,
      max_attempts: action.value === 'rewrite_scan' ? attempts.value : 1,
      budget_cents: action.value === 'rewrite' ? 0 : cap,
      model_selector: detectorModel.value,
    }
    preview.value = await request<Preview>('/api/jobs/preview', json('POST', body))
    previewRequest.value = body
    approvalKey.value = crypto.randomUUID()
  } catch (e) {
    fail(e)
  } finally {
    busy.value = false
  }
}
async function approve() {
  if (!preview.value || !previewRequest.value || submitting.value) return
  submitting.value = true
  error.value = ''
  try {
    const p = preview.value
    const job = await request<Job>(
      '/api/jobs',
      json('POST', {
        ...previewRequest.value,
        preview_id: p.preview_id,
        approved_cents: p.reserve_cents,
        idempotency_key: approvalKey.value,
      }),
    )
    jobs.value = [job, ...jobs.value.filter((j) => j.id !== job.id)]
    preview.value = null
    previewRequest.value = null
    reviewTarget.value = null
    inspector.value =
      job.action === 'review_scan' ||
      job.action === 'scan' ||
      (job.action === 'rewrite_scan' && scanOriginal.value)
        ? 'results'
        : 'draft'
    if (inspector.value === 'results') inspectId.value = job.source_version_id
    await nextTick()
    document.getElementById('results-title')?.focus()
    note('Started. You can stop at any time.')
    await refreshJobs().catch(fail)
  } catch (e) {
    fail(e)
    previewError.value = error.value
    await refreshJobs().catch(() => {})
  } finally {
    submitting.value = false
  }
}
async function refreshJobs() {
  jobs.value = await request<Job[]>('/api/jobs')
  const job = latestJob.value
  const signature = job
    ? [
        job.id,
        job.status,
        job.updated_at,
        job.best_version_id,
        job.reviewed_version_id,
        ...job.result_version_ids,
      ].join('|')
    : ''
  if (current.value && signature !== lastJobChange) {
    const oldId = current.value.id
    const doc = await request<DocumentRecord>(`/api/documents/${oldId}`)
    if (current.value?.id === oldId) {
      current.value = doc
      const latest = doc.versions.filter((v) => v.kind === 'rewrite').at(-1)
      const reviewed = reviewedResult(doc, job)
      const best = job?.action === 'review_scan' ? undefined : bestResult(doc, job)
      if (reviewed && job && !activeJob(job)) {
        if (reviewed.kind === 'rewrite') candidateId.value = reviewed.id
        inspectId.value = reviewed.id
        inspector.value = 'results'
      } else if (best && job?.status === 'completed') {
        if (best.kind === 'rewrite') candidateId.value = best.id
        inspectId.value = best.id
        inspector.value = 'results'
      } else if (latest && latest.id !== candidateId.value) {
        candidateId.value = latest.id
        inspectId.value = latest.id
        inspector.value = validScan(latest) ? 'results' : 'draft'
      }
      await refreshDocuments()
    }
  }
  lastJobChange = signature
}
async function cancelJob(id: string) {
  try {
    const job = await request<Job>(`/api/jobs/${id}/cancel`, json('POST'))
    jobs.value = jobs.value.map((j) => (j.id === id ? job : j))
    note('Cancellation requested. A scan already submitted may still be charged.')
  } catch (e) {
    fail(e)
  }
}
async function resumeJob(id: string) {
  try {
    const job = await request<Job>(`/api/jobs/${id}/resume`, json('POST'))
    jobs.value = jobs.value.map((j) => (j.id === id ? job : j))
    note('Retrieving the already submitted result. No replacement scan is submitted.')
    await refreshJobs().catch(fail)
  } catch (e) {
    fail(e)
  }
}
async function tick() {
  if (polling || !boot.value) return
  polling = true
  try {
    if (running.value) await refreshJobs()
    if (installActive.value) {
      install.value = await request<ModelInstall>('/api/model-install')
      if (!installActive.value) {
        await loadBootstrap(settingsOpen.value)
        if (install.value.status === 'completed' && boot.value.writer.available) {
          if (settingsOpen.value) settingsNotice.value = 'Hemmingway is ready.'
          else note('Hemmingway is ready.')
        }
      }
    }
  } catch (e) {
    fail(e)
  } finally {
    polling = false
  }
}
async function readModelInstall() {
  if (boot.value?.writer.provider !== 'mlx') return
  try {
    install.value = await request<ModelInstall>('/api/model-install')
  } catch (e) {
    installerError.value = e instanceof Error ? e.message : String(e)
  }
}
function openSettings() {
  modalReturnFocus = document.activeElement as HTMLElement
  settingsOpen.value = true
  writerKey.value = ''
  onlineSetupOnly.value = false
  replaceOnlineKey.value = false
  rememberHemmingway.value = false
  if (boot.value) {
    writerSettings.value = { ...boot.value.settings }
    writerMethod.value = usesHemmingwayAPI.value
      ? 'online'
      : boot.value.settings.provider === 'openai_compatible'
        ? 'custom'
        : localSupported.value
          ? 'local'
          : 'online'
  }
  settingsError.value = ''
  settingsNotice.value = ''
  void refreshRememberOption(true)
}
function changeWriterMethod() {
  writerKey.value = ''
  replaceOnlineKey.value = false
  rememberHemmingway.value = false
  settingsError.value = ''
  settingsNotice.value = ''
  const saved = boot.value?.settings
  if (writerMethod.value === 'online') return
  writerSettings.value = {
    ...writerSettings.value,
    provider: writerMethod.value === 'local' ? 'mlx' : 'openai_compatible',
    base_url:
      saved?.provider === 'openai_compatible' && !usesHemmingwayAPI.value ? saved.base_url : '',
    model_name:
      saved?.provider === 'openai_compatible' && !usesHemmingwayAPI.value ? saved.model_name : '',
  }
}
function openHemmingwaySetup() {
  openSettings()
  onlineSetupOnly.value = true
  writerMethod.value = 'online'
  changeWriterMethod()
}
async function saveHemmingway() {
  if (settingsBusy.value || !writerKey.value.trim()) return
  settingsBusy.value = true
  settingsError.value = ''
  const key = writerKey.value.trim()
  try {
    boot.value = await request<Bootstrap>(
      '/api/hemmingway-setup',
      json('POST', { writer_key: key }),
    )
    writerSettings.value = { ...boot.value.settings }
    writerKey.value = ''
    let message = 'Hemmingway API is configured for this session.'
    if (rememberHemmingway.value && vaultAvailable.value && window.proseDesktop?.saveCredentials) {
      try {
        const result = await window.proseDesktop.saveCredentials({
          writer_key: key,
          writer_base_url: HEMMINGWAY_ENDPOINT,
        })
        message = result?.remembered
          ? 'Hemmingway API is configured. Your key is saved securely on this Mac.'
          : 'Hemmingway API is ready for this session. Your Mac could not remember the key.'
      } catch {
        message = 'Hemmingway API is ready for this session. Your Mac could not remember the key.'
      }
    }
    settingsOpen.value = false
    note(message)
  } catch (e) {
    settingsError.value = e instanceof Error ? e.message : String(e)
  } finally {
    settingsBusy.value = false
  }
}
async function connectKeys(kind: 'pangram' | 'writer' = 'pangram') {
  settingsBusy.value = true
  settingsError.value = ''
  settingsNotice.value = ''
  try {
    const credentials: Record<string, string> = {}
    if (kind === 'pangram' && pangramKey.value.trim())
      credentials.pangram_key = pangramKey.value.trim()
    if (kind === 'writer' && writerKey.value.trim()) {
      credentials.writer_key = writerKey.value.trim()
      credentials.writer_base_url = writerSettings.value.base_url?.trim() || ''
    }
    if (!Object.keys(credentials).length) throw Error('Enter an API key to connect.')
    let persistenceMessage = ''
    if (rememberKey.value && window.proseDesktop?.saveCredentials) {
      const result = await window.proseDesktop.saveCredentials(credentials)
      persistenceMessage = result?.message || ''
    } else await request('/api/credentials', json('POST', credentials))
    pangramKey.value = ''
    writerKey.value = ''
    showKey.value = false
    keyOpen.value = false
    await loadBootstrap(true)
    settingsNotice.value =
      persistenceMessage || (kind === 'writer' ? 'Connected. No paid scans were submitted.' : '')
    if (kind === 'pangram' && !settingsOpen.value) {
      await nextTick()
      focusNextAction()
    }
  } catch (e) {
    settingsError.value = e instanceof Error ? e.message : String(e)
    await loadBootstrap(true).catch(() => {})
  } finally {
    settingsBusy.value = false
  }
}
async function forgetKeys() {
  settingsBusy.value = true
  try {
    if (window.proseDesktop?.forgetCredentials) await window.proseDesktop.forgetCredentials()
    else await request('/api/credentials', json('DELETE'))
    pangramKey.value = ''
    writerKey.value = ''
    rememberKey.value = false
    await loadBootstrap()
    settingsNotice.value = 'API keys cleared.'
  } catch (e) {
    settingsError.value = e instanceof Error ? e.message : String(e)
  } finally {
    settingsBusy.value = false
  }
}
async function saveWriter() {
  settingsBusy.value = true
  settingsError.value = ''
  try {
    await request('/api/settings', json('PUT', writerSettings.value))
    await loadBootstrap()
    settingsNotice.value = 'Writer settings saved.'
  } catch (e) {
    settingsError.value = e instanceof Error ? e.message : String(e)
  } finally {
    settingsBusy.value = false
  }
}
async function installModel() {
  if (!licenseAccepted.value || installerBusy.value || installActive.value) return
  installerBusy.value = true
  installerError.value = ''
  try {
    install.value = await request<ModelInstall>(
      '/api/model-install',
      json('POST', { acknowledge_noncommercial: true }),
    )
  } catch (e) {
    installerError.value = e instanceof Error ? e.message : String(e)
  } finally {
    installerBusy.value = false
  }
}
async function cancelInstall() {
  if (installerBusy.value || !installActive.value) return
  installerBusy.value = true
  installerError.value = ''
  try {
    install.value = await request<ModelInstall>('/api/model-install/cancel', json('POST'))
  } catch (e) {
    installerError.value = e instanceof Error ? e.message : String(e)
  } finally {
    installerBusy.value = false
  }
}
async function externalLink(event: MouseEvent, url: string) {
  if (window.proseDesktop?.openExternal) {
    event.preventDefault()
    try {
      await window.proseDesktop.openExternal(url)
    } catch (e) {
      settingsError.value = e instanceof Error ? e.message : String(e)
    }
  }
}
function changeKey() {
  keyOpen.value = true
  settingsError.value = ''
  settingsNotice.value = ''
}
function cancelKey() {
  keyOpen.value = false
  pangramKey.value = ''
  showKey.value = false
}
const activeDialog = computed(() =>
  preview.value
    ? 'preview'
    : reviewTarget.value
      ? 'review'
      : settingsOpen.value
        ? 'settings'
        : sidebarOpen.value
          ? 'library'
          : null,
)
let modalReturnFocus: HTMLElement | null = null
let reviewReturnFocus: HTMLElement | null = null
function focusNextAction() {
  const next = document.querySelector<HTMLElement>(
    '.writer-onboarding button:not(:disabled), .run-action button:not(:disabled), #pangram-key',
  )
  const target = next || document.querySelector<HTMLElement>('[contenteditable=true]')
  target?.focus()
}
function visibleDialog() {
  return Array.from(document.querySelectorAll<HTMLElement>('[role=dialog]')).find(
    (el) => el.getClientRects().length,
  )
}
watch(activeDialog, async (open, previous) => {
  const active = document.activeElement as HTMLElement | null
  if (open && !previous && active && active !== document.body && !active.closest('[role=dialog]'))
    modalReturnFocus = active
  if (open === 'preview' && previous === 'review')
    reviewReturnFocus = active?.closest('[role=dialog]')
      ? active
      : visibleDialog()?.querySelector<HTMLElement>('button[type=submit]') || null
  await nextTick()
  if (open && activeDialog.value === open) {
    const dialog = visibleDialog()
    if (
      open === 'review' &&
      previous === 'preview' &&
      reviewReturnFocus?.isConnected &&
      dialog?.contains(reviewReturnFocus)
    ) {
      reviewReturnFocus.focus()
    } else {
      dialog?.querySelector<HTMLElement>('button:not(:disabled)')?.focus()
    }
  } else if (
    !open &&
    !activeDialog.value &&
    (!document.activeElement ||
      document.activeElement === document.body ||
      document.activeElement.closest('[role=dialog]'))
  ) {
    if (
      modalReturnFocus?.isConnected &&
      modalReturnFocus.getClientRects().length &&
      !modalReturnFocus.matches(':disabled')
    )
      modalReturnFocus.focus()
    else focusNextAction()
    modalReturnFocus = null
    reviewReturnFocus = null
  }
})
function modalKeys(event: KeyboardEvent) {
  const dialog = visibleDialog()
  if (!dialog) return
  if (event.key === 'Escape' && !submitting.value) {
    if (preview.value) preview.value = null
    else if (reviewTarget.value) reviewTarget.value = null
    else if (settingsOpen.value) settingsOpen.value = false
    else sidebarOpen.value = false
    return
  }
  if (event.key !== 'Tab') return
  const elements = Array.from(
    dialog.querySelectorAll<HTMLElement>(
      'button:not(:disabled),a[href],input:not(:disabled),select:not(:disabled),textarea:not(:disabled),summary',
    ),
  ).filter((e) => e.getClientRects().length)
  const first = elements[0],
    last = elements.at(-1)
  if (event.shiftKey && document.activeElement === first) {
    event.preventDefault()
    last?.focus()
  } else if (!event.shiftKey && document.activeElement === last) {
    event.preventDefault()
    first?.focus()
  }
}
onMounted(async () => {
  document.addEventListener('keydown', modalKeys)
  try {
    await initializeTransport()
    await connect()
  } catch (e) {
    loading.value = false
    fail(e)
  }
  poll = setInterval(tick, 1800)
})
onUnmounted(() => {
  if (poll) clearInterval(poll)
  document.removeEventListener('keydown', modalKeys)
})
</script>

<template>
  <div class="app-shell">
    <div class="workspace" :inert="!!activeDialog">
      <header class="app-header">
        <h1>Rewrite and check</h1>
        <nav aria-label="Workspace actions">
          <button
            v-if="current || plain.trim()"
            class="button secondary"
            @click="newDocument"
            :disabled="busy"
          >
            New text
          </button>
          <button class="button secondary" @click="sidebarOpen = true" aria-label="Saved documents">
            Saved documents
          </button>
          <button class="text-button" @click="openSettings">Writing settings</button>
        </nav>
      </header>
      <p v-if="loading" class="notice" role="status">Connecting to the local service…</p>
      <p v-if="error && !preview" class="notice error" role="alert">{{ error }}</p>
      <p v-if="notice" class="notice success" role="status">{{ notice }}</p>
      <form v-if="tokenNeeded" class="reconnect" @submit.prevent="connect">
        <h2>Reconnect this window</h2>
        <p>Reopen the app launch link, or paste its local session token.</p>
        <label
          >Local session token<input v-model="tokenInput" type="password" autocomplete="off"
        /></label>
        <button class="button primary" type="submit">Reconnect</button>
      </form>
      <main>
        <section
          class="step-section"
          aria-labelledby="text-title"
          @dragover.prevent="dragging = true"
          @dragleave.prevent="dragging = false"
          @drop.prevent="importFile($event.dataTransfer?.files[0])"
          :class="{ dragging }"
        >
          <div class="section-title">
            <h2 id="text-title">Add text</h2>
            <button class="button secondary" @click="fileInput?.click()" :disabled="busy">
              Upload a file
            </button>
          </div>
          <p class="section-help">
            Paste text or upload a Word, text, Markdown, or text-based PDF file. Your original is
            saved on this device when you continue.
          </p>
          <input
            ref="fileInput"
            type="file"
            accept=".txt,.md,.docx,.pdf"
            hidden
            @change="importFile(($event.target as HTMLInputElement).files?.[0])"
          />
          <div v-if="current" class="document-meta">
            <strong>{{ current.title }}</strong>
            <span>{{ wordCount.toLocaleString() }} words</span>
          </div>
          <p v-if="generatedOriginal" class="section-help">
            Original draft generated by
            {{ generatedOriginal.provenance.provider === 'anthropic' ? 'Anthropic' : 'OpenAI' }} ·
            {{ generatedOriginal.provenance.model }}
          </p>
          <div v-if="current?.warnings.length" class="notice warning">
            <strong>Check the imported text</strong>
            <p v-for="message in current.warnings" :key="message">{{ message }}</p>
          </div>
          <RichEditor
            v-model="html"
            :disabled="loading"
            @normalized="editorLoaded"
            @text-change="plain = $event"
          />
          <div class="editor-foot">
            <span v-if="!current" class="word-count fineprint"
              >{{ wordCount.toLocaleString() }} words</span
            >
            <span v-else class="save-state" role="status">{{
              dirty ? 'Unsaved changes' : 'All versions saved'
            }}</span>
            <button
              v-if="plain.trim()"
              class="text-button"
              @click="save"
              :disabled="busy || !dirty"
            >
              Save version
            </button>
            <details v-if="!current && plain.trim()" class="document-tools">
              <summary>Document title</summary>
              <label
                >Title<input
                  v-model="title"
                  aria-label="Document title"
                  placeholder="Document title"
              /></label>
            </details>
            <details v-if="current" class="document-tools">
              <summary>Versions & export</summary>
              <div class="detail-content">
                <label
                  >Saved source version<select
                    :value="selectedId"
                    aria-label="Select saved source version"
                    @change="selectVersion(($event.target as HTMLSelectElement).value)"
                  >
                    <option v-for="(v, i) in current.versions" :key="v.id" :value="v.id">
                      {{ versionName(v, i) }}
                    </option>
                  </select></label
                >
                <button class="button secondary" @click="originalDownload">
                  Download original
                </button>
                <label
                  >Export working version<select
                    aria-label="Export working version"
                    value=""
                    @change="exportSelection"
                  >
                    <option disabled value="">Choose format</option>
                    <option value="txt">Text (.txt)</option>
                    <option value="md">Markdown (.md)</option>
                    <option value="docx">Word (.docx)</option>
                  </select></label
                >
              </div>
            </details>
          </div>
        </section>

        <section class="step-section action-section" aria-labelledby="action-title">
          <div class="action-heading">
            <h2 id="action-title">{{ actionTitle }}</h2>
            <button
              type="button"
              class="text-button"
              aria-controls="workflow-options"
              :aria-expanded="actionOptionsOpen"
              @click="actionOptionsOpen = !actionOptionsOpen"
            >
              Change action
            </button>
          </div>
          <p class="action-help" v-if="action === 'rewrite_scan'">
            {{
              scanOriginal
                ? 'Pangram checks your original first.'
                : 'The app starts with a rewrite.'
            }}
            The app rewrites and checks until Pangram labels a version Human or you reach your
            budget or attempt limit.
          </p>
          <p v-else class="action-help">
            {{
              action === 'scan'
                ? 'Send this text to Pangram for one check.'
                : 'Save a new draft without sending it to Pangram.'
            }}
          </p>
          <div
            v-show="actionOptionsOpen"
            id="workflow-options"
            class="action-choices"
            role="radiogroup"
            aria-labelledby="action-title"
          >
            <label v-for="choice in actions" :key="choice.value" class="action-choice">
              <input
                v-model="action"
                type="radio"
                name="workflow"
                @click="setupRequested = true"
                @change="setupRequested = true"
                :value="choice.value"
                :aria-label="choice.name"
                :aria-describedby="'hint-' + choice.value"
              />
              <span
                ><strong>{{ choice.name }}</strong
                ><small :id="'hint-' + choice.value">{{ choice.description }}</small></span
              >
            </label>
          </div>
          <section
            v-if="showSetup && wantsScan"
            class="connection-section"
            :class="{ compact: boot?.pangram.configured && !keyOpen }"
            aria-labelledby="connection-title"
          >
            <div v-if="needsKey || keyOpen" class="section-title">
              <h3 id="connection-title">
                {{ keyOpen && !needsKey ? 'Change Pangram key' : 'Connect Pangram' }}
              </h3>
              <span v-if="!needsKey" class="connection-status">Connected</span>
            </div>
            <div v-if="boot?.pangram.configured && !keyOpen" class="connected-row">
              <p>
                <strong id="connection-title" class="connection-status">Pangram connected</strong
                ><span v-if="balance"> · {{ balance }}</span>
              </p>
              <button class="text-button" @click="changeKey">Change key</button>
            </div>
            <form v-else @submit.prevent="connectKeys('pangram')" class="key-form">
              <p class="section-help">
                <a
                  href="https://www.pangram.com/apikey"
                  target="_blank"
                  rel="noopener noreferrer"
                  @click="externalLink($event, 'https://www.pangram.com/apikey')"
                  >Get a Pangram API key</a
                >, then paste it below. Connecting your account is free. You’ll see the scan cost
                before sending text to Pangram.
              </p>
              <label for="pangram-key">Pangram API key</label>
              <div class="key-input-row">
                <div class="secret-input">
                  <input
                    id="pangram-key"
                    v-model="pangramKey"
                    :type="showKey ? 'text' : 'password'"
                    autocomplete="off"
                    autocapitalize="off"
                    spellcheck="false"
                    placeholder="Paste your API key"
                    aria-describedby="key-storage"
                  /><button
                    type="button"
                    class="text-button"
                    :aria-label="showKey ? 'Hide API key' : 'Show API key'"
                    @click="showKey = !showKey"
                  >
                    {{ showKey ? 'Hide' : 'Show' }}
                  </button>
                </div>
                <button
                  class="button primary"
                  type="submit"
                  :disabled="settingsBusy || !pangramKey.trim()"
                >
                  <LoaderCircle v-if="settingsBusy" class="spin" :size="16" />{{
                    settingsBusy ? 'Connecting…' : 'Connect key'
                  }}
                </button>
              </div>
              <div class="key-help">
                <span id="key-storage" class="fineprint">{{
                  rememberKey
                    ? 'Saved securely on this device after connection.'
                    : 'This key lasts for this app session.'
                }}</span>
              </div>
              <label v-if="vaultAvailable" class="checkbox-label"
                ><input v-model="rememberKey" type="checkbox" />Remember this key securely on this
                device</label
              >

              <div v-if="boot?.pangram.configured" class="key-actions">
                <button type="button" class="text-button" @click="cancelKey">Cancel</button
                ><button
                  type="button"
                  class="text-button"
                  @click="forgetKeys"
                  :disabled="settingsBusy"
                >
                  Forget saved keys
                </button>
              </div>
            </form>
            <p v-if="settingsError && !settingsOpen" class="notice error" role="alert">
              {{ settingsError }}
            </p>
            <p v-if="settingsNotice && !settingsOpen" class="notice success" role="status">
              {{ settingsNotice }}
            </p>
          </section>
          <section
            v-if="
              showSetup &&
              !needsKey &&
              (!keyOpen || !wantsScan) &&
              wantsRewrite &&
              (writerMissing || installActive) &&
              boot
            "
            class="writer-onboarding"
            aria-labelledby="writer-setup-title"
          >
            <h3 id="writer-setup-title">Set up rewriting</h3>
            <p class="section-help">
              Hemmingway can rewrite your text online using a separate paid account.<template
                v-if="boot.writer.can_install"
              >
                You can also download the writer and run it on this Mac for free.</template
              >
            </p>
            <button
              v-if="!installActive"
              type="button"
              class="button primary"
              @click="openHemmingwaySetup"
            >
              Use Hemmingway online
            </button>
            <details
              v-if="boot.writer.can_install || installActive"
              class="download-choice"
              :open="localDownloadOpen || installActive"
              @toggle="localDownloadOpen = ($event.target as HTMLDetailsElement).open"
            >
              <summary>Download for this Mac</summary>
              <ModelDownload
                v-model="licenseAccepted"
                :state="install"
                :total-bytes="boot.writer.download_bytes"
                :active="installActive"
                :busy="installerBusy"
                :error="installerError"
                @start="installModel"
                @cancel="cancelInstall"
              />
            </details>
            <button v-else-if="!usesHemmingwayAPI" class="text-button" @click="openSettings">
              Use another writing service
            </button>
          </section>
        </section>

        <section
          v-if="
            plain.trim() &&
            setupComplete &&
            (!keyOpen || !wantsScan) &&
            !(wantsRewrite && installActive)
          "
          class="step-section run-section"
          aria-labelledby="run-title"
        >
          <h2 id="run-title">{{ wantsScan ? 'Scan budget' : 'Ready to rewrite' }}</h2>
          <p v-if="wantsRewrite && !writerMissing" class="section-help">{{ writerDestination }}</p>
          <p v-if="wantsScan" class="section-help">
            {{
              action === 'scan'
                ? 'Your selected text goes to Pangram for one check.'
                : scanOriginal
                  ? 'Pangram receives the original and each eligible rewrite.'
                  : 'Pangram receives each eligible rewrite.'
            }}
            The standard scan rate is $0.05 per 100 words, rounded up for each scan.
          </p>
          <p v-if="rewriteTooLong" class="notice error" role="alert">
            This text has {{ wordCount.toLocaleString() }} words. Rewrites support up to 6,000 words
            at a time. Save a shorter section as a new document; the full original stays in your
            library.
          </p>
          <p v-if="blockedSourceScan" class="notice error" role="alert">
            This saved version has unresolved review flags. Correct the flagged issues and save a
            new version before scanning it.
          </p>
          <p v-if="unsupportedPricing" class="notice warning" role="alert">
            A safe cost preview is only available for Pangram 4. Choose pangram-4 in More options,
            or reconnect a key with access to that model.
          </p>
          <div class="run-options">
            <label v-if="wantsScan"
              >Maximum scan budget<span class="currency-input"
                ><span>$</span
                ><input
                  v-model="budget"
                  aria-label="Maximum scan budget in dollars"
                  type="number"
                  min="0"
                  step="0.05" /></span
            ></label>
            <div class="run-action">
              <button
                class="button primary"
                @click="makePreview"
                :disabled="
                  busy ||
                  loading ||
                  !!currentRunning ||
                  writerMissing ||
                  (wantsRewrite && installActive) ||
                  !plain.trim() ||
                  rewriteTooLong ||
                  blockedSourceScan ||
                  needsKey ||
                  unsupportedPricing
                "
              >
                <LoaderCircle v-if="busy" class="spin" :size="17" />{{
                  action === 'rewrite' ? 'Review rewrite' : 'Review cost'
                }}
              </button>
            </div>
          </div>
          <details
            v-if="wantsScan"
            class="advanced-options"
            :open="advanced"
            @toggle="advanced = ($event.target as HTMLDetailsElement).open"
          >
            <summary>More options</summary>
            <div class="detail-content">
              <label
                >Pangram model<select v-model="detectorModel" aria-label="Pangram model">
                  <option disabled value="">
                    {{ boot?.pangram.configured ? 'Choose a model' : 'Connect a Pangram key' }}
                  </option>
                  <option v-for="model in boot?.pangram.models" :key="model" :value="model">
                    {{ model }}
                  </option>
                </select></label
              >
              <label v-if="action === 'rewrite_scan'" class="checkbox-label"
                ><input v-model="scanOriginal" type="checkbox" />Check the original first and stop
                if Pangram labels it Human</label
              >
              <label v-if="action === 'rewrite_scan'"
                >Maximum attempts<select v-model.number="attempts">
                  <option v-for="n in 5" :key="n" :value="n">
                    {{ n }} {{ n === 1 ? 'attempt' : 'attempts' }}
                  </option>
                </select></label
              >
            </div>
          </details>
        </section>

        <section
          v-if="resultVisible"
          class="step-section result-section"
          aria-labelledby="results-title"
        >
          <h2 id="results-title" tabindex="-1">Results</h2>
          <p v-if="current?.title && current.title !== 'Untitled document'" class="section-help">
            {{ current.title }}
          </p>
          <div
            v-if="
              latestJob &&
              !(
                latestJob.status === 'completed' &&
                latestJob.stop_reason === 'human' &&
                inspector === 'results' &&
                scan?.label === 'Human' &&
                latestJob.best_version_id === inspected?.id
              )
            "
            class="job-status-panel"
            aria-live="polite"
          >
            <div class="section-title">
              <strong>{{
                activeJob(latestJob)
                  ? 'Working'
                  : latestJob.status === 'completed'
                    ? 'Finished'
                    : latestJob.status
              }}</strong><button
                v-if="activeJob(latestJob)"
                class="button secondary"
                @click="cancelJob(latestJob.id)"
              >
                Stop
              </button>
            </div>
            <p>{{ latestJob.message || latestJob.phase }}</p>
            <p class="fineprint">
              Attempt {{ latestJob.attempt }} of {{ latestJob.max_attempts }} · Estimated scan spend
              {{ money(latestJob.spent_cents) }} · {{ money(latestJob.reserved_cents) }} allocated
              for scans
            </p>
            <button
              v-if="['uncertain', 'interrupted'].includes(latestJob.status)"
              class="button secondary"
              @click="resumeJob(latestJob.id)"
            >
              Retrieve submitted result
            </button>
            <p v-if="latestJob.error" class="notice error">{{ latestJob.error }}</p>
          </div>
          <div v-if="candidate || current?.versions.some((v) => v.scans.length)">
            <div
              class="result-tabs"
              role="tablist"
              aria-label="Result views"
              @keydown="navigateResultTabs"
            >
              <button
                v-for="tab in candidate
                  ? (['draft', 'compare', 'results'] as const)
                  : (['results'] as const)"
                :key="tab"
                role="tab"
                :aria-selected="inspector === tab"
                :tabindex="inspector === tab ? 0 : -1"
                @click="inspector = tab"
              >
                {{ { draft: 'Rewrite', compare: 'Changes', results: 'Pangram' }[tab] }}
              </button>
            </div>
            <div v-if="inspector === 'draft' && candidate" class="result-body">
              <div class="candidate-bar">
                <label
                  >Saved rewrite<select
                    v-model="candidateId"
                    aria-label="Select rewrite candidate"
                    @change="inspectId = candidateId"
                  >
                    <option
                      v-for="(v, i) in current?.versions.filter((v) => v.kind === 'rewrite')"
                      :key="v.id"
                      :value="v.id"
                    >
                      {{ versionName(v, i + 1) }} · {{ relativeDate(v.created_at) }}
                    </option>
                  </select></label
                ><span class="badge" :class="labelClass(validScan(candidate)?.label)">{{
                  validScan(candidate)?.label || 'Not scanned'
                }}</span>
              </div>
              <div
                v-if="candidate.quality?.blockers?.length"
                class="notice warning blocker-summary"
              >
                <strong>Review required · scan blocked</strong>
                <p v-for="message in candidate.quality.blockers" :key="message">{{ message }}</p>
                <p v-if="candidate.quality.added_literals?.length">
                  New numbers or links: {{ candidate.quality.added_literals.join(', ') }}
                </p>
                <p v-if="candidate.quality.missing_literals.length">
                  Missing items: {{ candidate.quality.missing_literals.join(', ') }}
                </p>
              </div>
              <div class="document-preview" v-html="clean(candidate.html)" />
              <p class="fineprint">
                Compare names, facts, and direct quotations with your original before using this
                draft.
              </p>
              <div class="candidate-actions">
                <button
                  v-if="reviewScan(candidate)"
                  class="button secondary"
                  :disabled="busy || running"
                  @click="openReview(candidate)"
                >
                  Review facts and recheck
                </button>
                <button class="button secondary" @click="selectVersion(candidate.id)">
                  Open in editor</button
                ><button class="button secondary" @click="exportVersion('docx', candidate.id)">
                  Download Word</button
                ><button class="text-button" @click="exportVersion('txt', candidate.id)">TXT</button
                ><button class="text-button" @click="exportVersion('md', candidate.id)">
                  Markdown
                </button>
              </div>
              <details v-if="candidate.quality.warnings.length">
                <summary>Review notes</summary>
                <p v-for="warning in candidate.quality.warnings" :key="warning">{{ warning }}</p>
              </details>
            </div>
            <div v-else-if="inspector === 'compare' && candidate && selected" class="result-body">
              <p class="fineprint">
                Compared with the saved text used to make this rewrite.
                <span class="added">Added</span> <span class="removed">Removed</span>
              </p>
              <div class="text-diff">
                <span
                  v-for="(part, i) in changes"
                  :key="i"
                  :class="{ added: part.added, removed: part.removed }"
                  >{{ part.value }}</span
                >
              </div>
            </div>
            <div v-else-if="inspector === 'results'" class="result-body">
              <label
                >Results for<select v-model="inspectId" aria-label="Select version to inspect">
                  <option v-for="(v, i) in current?.versions" :key="v.id" :value="v.id">
                    {{ versionName(v, i) }} · {{ v.word_count }} words
                  </option>
                </select></label
              >
              <FrontierReviewResult
                v-if="displayedReview && inspected"
                :review="displayedReview"
                :before="reviewParent"
                :after="inspected"
              />
              <template v-if="scan"
                ><div class="score-card" :class="labelClass(scan.label)">
                  <span>Pangram’s label for this version</span>
                  <strong>{{ scan.label }}</strong>
                  <p v-if="humanFraction !== null">
                    Pangram marked {{ (humanFraction * 100).toFixed(1) }}% of this text as Human.
                  </p>
                  <small v-if="scan.provider_version">Pangram {{ scan.provider_version }}</small>
                </div>
                <div v-if="inspected" class="candidate-actions">
                  <button class="button primary" @click="exportVersion('docx', inspected.id)">
                    Download Word
                  </button>
                  <button
                    v-if="inspected.kind === 'rewrite'"
                    class="button secondary"
                    @click="compareRewrite(inspected.id)"
                  >
                    Compare with original
                  </button>
                  <button
                    v-if="reviewScan(inspected)"
                    class="text-button"
                    :disabled="busy || running"
                    @click="openReview(inspected)"
                  >
                    Review facts and recheck
                  </button>
                </div>
                <details class="scan-details">
                  <summary>Scan details</summary>
                  <p>
                    {{
                      scan.cached
                        ? 'Reused the saved check for this exact text.'
                        : 'Estimated cost for this check: ' + money(scan.estimated_cents) + '.'
                    }}
                    Editing the text creates a new version with its own result.
                  </p>
                  <details v-if="windowResults.length">
                    <summary>Passage results</summary>
                    <pre>{{ pretty(windowResults) }}</pre>
                  </details>
                  <details>
                    <summary>Full Pangram response</summary>
                    <pre>{{ pretty(scan.raw_response) }}</pre>
                  </details>
                  <details>
                    <summary>Source and model details</summary>
                    <pre>{{
                      pretty({
                        detector: scan.model_selector,
                        text_sha256: scan.text_sha256,
                        version_id: scan.version_id,
                        created_at: scan.created_at,
                        writer: inspected?.provenance,
                      })
                    }}</pre>
                  </details>
                </details></template
              >
              <template v-else
                ><p>This version hasn’t been checked.</p>
                <button
                  v-if="
                    inspected &&
                    !inspected.quality?.blockers?.length &&
                    displayedReview?.verified !== false
                  "
                  class="button secondary"
                  @click="selectForScan(inspected.id)"
                >
                  Select this text to scan
                </button></template
              >
            </div>
          </div>
          <details v-if="latestJob" class="history-details">
            <summary>All attempts & activity</summary>
            <article
              v-for="job in jobs.filter((j) => j.document_id === current?.id)"
              :key="job.id"
              class="job-card"
            >
              <strong
                >{{
                  {
                    scan: 'Pangram check',
                    rewrite: 'Rewrite',
                    rewrite_scan: 'Rewrite and check',
                    review_scan: 'Factual review and recheck',
                  }[job.action]
                }}
                · {{ job.status }}</strong
              >
              <p>{{ job.message }}</p>
              <p>
                Attempt {{ job.attempt }} of {{ job.max_attempts }} · Estimated scan spend
                {{ money(job.spent_cents) }}
              </p>
              <ol class="event-list">
                <li v-for="(event, i) in job.events" :key="i">
                  <time>{{ relativeDate(event.time) }}</time>{{ event.message }}
                </li>
              </ol>
            </article>
          </details>
        </section>
      </main>
    </div>

    <div v-if="sidebarOpen" class="modal-backdrop" @click.self="sidebarOpen = false">
      <section
        class="modal library-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="library-title"
      >
        <button
          class="icon-button modal-close"
          aria-label="Close saved documents"
          @click="sidebarOpen = false"
        >
          <X :size="20" />
        </button>
        <h2 id="library-title">Saved documents</h2>
        <label
          >Search documents<input
            v-model="search"
            aria-label="Search documents"
            placeholder="Find a document"
        /></label>
        <nav class="document-list" aria-label="Saved documents">
          <button
            v-for="doc in filteredDocuments"
            :key="doc.id"
            class="document-item"
            @click="openDocument(doc.id)"
          >
            <strong>{{ doc.title }}</strong><span
              >{{ doc.word_count.toLocaleString() }} words · {{ doc.version_count }} versions</span
            >
          </button>
          <p v-if="!filteredDocuments.length">
            {{
              documents.length
                ? 'No matching documents.'
                : 'Saved text and imports will appear here.'
            }}
          </p>
        </nav>
      </section>
    </div>

    <div
      v-if="reviewTarget && targetScan"
      v-show="!preview"
      class="modal-backdrop"
      @click.self="reviewTarget = null"
    >
      <FrontierReviewSetup
        :version="reviewTarget"
        :name="
          versionName(
            reviewTarget,
            current?.versions.findIndex((v) => v.id === reviewTarget?.id) || 0,
          )
        "
        :scan="targetScan"
        :initial-budget="budget"
        :catalog="boot?.frontier_review"
        :pangram-ready="
          !!boot?.pangram.configured && boot.pangram.models.includes(targetScan.model_selector)
        "
        @close="reviewTarget = null"
        @connect-pangram="setupReviewPangram"
        @preview="showReviewPreview"
      />
    </div>
    <div
      v-if="preview && previewRequest"
      class="modal-backdrop"
      @click.self="!submitting && (preview = null)"
    >
      <section
        class="modal preview-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="preview-title"
      >
        <button
          class="icon-button modal-close"
          aria-label="Close workflow preview"
          :disabled="submitting"
          @click="preview = null"
        >
          <X :size="20" />
        </button>
        <h2 id="preview-title">
          {{
            previewRequest.action === 'review_scan'
              ? 'Approve factual review and recheck'
              : previewRequest.action === 'rewrite'
                ? 'Start this rewrite?'
                : 'Review scan cost'
          }}
        </h2>
        <p>
          {{
            previewRequest.action === 'review_scan'
              ? `${previewRequest.review_model} receives your original and selected version for a factual review. If it makes corrections, it verifies them in a second request. Your reviewer account pays these fees separately from the Pangram spending limit.`
              : previewRequest.action === 'rewrite'
                ? 'Create a saved rewrite. Your original is kept.'
                : previewRequest.action === 'scan'
                  ? 'Pangram will check your selected text once.'
                  : previewRequest.scan_original
                    ? 'Pangram will check the original and eligible rewrites.'
                    : 'Pangram will check eligible rewrites.'
          }}
        </p>
        <p v-if="previewError" class="notice error" role="alert">{{ previewError }}</p>
        <dl class="preview-stats">
          <div>
            <dt>Saved source</dt>
            <dd>{{ preview.source_words.toLocaleString() }} words</dd>
          </div>
          <div v-if="previewRequest.action === 'rewrite_scan'">
            <dt>Maximum attempts</dt>
            <dd>{{ preview.max_attempts }}</dd>
          </div>
          <div v-if="previewRequest.action !== 'rewrite'">
            <dt>Maximum scans</dt>
            <dd>{{ preview.max_scans }}</dd>
          </div>
          <div v-if="previewRequest.action !== 'rewrite'">
            <dt>Estimated scan cost</dt>
            <dd>{{ money(preview.estimated_cents) }}</dd>
          </div>
          <div v-if="previewRequest.action !== 'rewrite'" class="reserve-stat">
            <dt>Scan spending limit for this run</dt>
            <dd>{{ money(preview.reserve_cents) }}</dd>
          </div>
        </dl>
        <p
          v-if="
            preview.budget_limited &&
            previewApproval(preview, previewRequest.budget_cents) &&
            !preview.max_attempts
          "
          class="notice warning"
        >
          Only the original can be checked with this budget. Increase it to include a rewrite and
          another check.
        </p>
        <p v-if="preview.cached" class="notice success">An exact cached result can be reused.</p>
        <p v-if="previewRequest.action === 'review_scan'">
          After verification, the complete corrected text goes to Pangram. An existing score for
          identical text can be reused.
        </p>
        <p v-else-if="previewRequest.action !== 'scan'">{{ writerDestination }}</p>
        <p v-if="previewRequest.action === 'rewrite_scan'">
          Stops when Pangram labels a version Human, your budget or attempt limit is reached, or a
          request cannot be completed.
        </p>
        <p v-if="previewRequest.action !== 'rewrite'" class="fineprint">
          The app includes a buffer for word counts and stops starting scans at this limit. Your
          Pangram account determines the final charge.
        </p>
        <details v-if="previewRequest.action !== 'rewrite'">
          <summary>Estimate details</summary>
          <p v-if="previewRequest.action !== 'scan'">{{ preview.writer_cost_note }}</p>
          <ul>
            <li v-for="message in preview.notes" :key="message">{{ message }}</li>
          </ul>
        </details>
        <p
          v-if="!previewApproval(preview, previewRequest.budget_cents)"
          class="notice error"
          role="alert"
        >
          The estimated total with its buffer exceeds your scan budget. Go back to raise the budget
          or check less text.
        </p>
        <div class="modal-actions">
          <button class="button secondary" :disabled="submitting" @click="preview = null">
            Go back</button
          ><button
            class="button primary"
            :disabled="submitting || !previewApproval(preview, previewRequest.budget_cents)"
            @click="approve"
          >
            <LoaderCircle v-if="submitting" class="spin" :size="16" />{{
              previewRequest.action === 'review_scan'
                ? 'Approve review and recheck'
                : preview.reserve_cents > 0
                  ? 'Approve up to ' + money(preview.reserve_cents)
                  : preview.cached && previewRequest.action === 'scan'
                    ? 'Use cached result'
                    : previewRequest.action === 'rewrite'
                      ? 'Start rewrite'
                      : 'Run workflow'
            }}
          </button>
        </div>
      </section>
    </div>

    <div v-if="settingsOpen" class="modal-backdrop" @click.self="settingsOpen = false">
      <section
        class="modal settings-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="settings-title"
      >
        <button
          class="icon-button modal-close"
          aria-label="Close settings"
          @click="settingsOpen = false"
        >
          <X :size="20" />
        </button>
        <h2 id="settings-title">
          {{ onlineSetupOnly ? 'Use Hemmingway online' : 'Writing settings' }}
        </h2>
        <p v-if="settingsError" class="notice error" role="alert">{{ settingsError }}</p>
        <p v-if="settingsNotice" class="notice success" role="status">{{ settingsNotice }}</p>
        <label v-if="!onlineSetupOnly">
          Writing method
          <select v-model="writerMethod" :disabled="settingsBusy" @change="changeWriterMethod">
            <option v-if="localSupported" value="local">Hemmingway on this Mac</option>
            <option value="online">Hemmingway online</option>
            <option value="custom">Other writing service (advanced)</option>
          </select>
        </label>
        <template v-if="writerMethod === 'online'">
          <p>
            Hemmingway receives the text you send for rewriting and bills your Hemmingway account.
          </p>
          <p v-if="onlineKeyReady" role="status">
            Your Hemmingway key is connected.
            <button class="text-button" type="button" @click="replaceOnlineKey = true">
              Change key
            </button>
          </p>
          <template v-else>
            <p>
              <a
                href="https://hemmingway.io/platform/#keys"
                target="_blank"
                rel="noopener noreferrer"
                @click="externalLink($event, 'https://hemmingway.io/platform/#keys')"
                >Get a Hemmingway API key</a
              >, then paste it below.
            </p>
            <label>
              Hemmingway API key
              <input
                v-model="writerKey"
                type="password"
                autocomplete="off"
                autocapitalize="off"
                spellcheck="false"
                aria-describedby="writer-key-storage"
                @keydown.enter.prevent="saveHemmingway"
              />
            </label>
            <label v-if="canRememberHemmingway" class="checkbox-label">
              <input v-model="rememberHemmingway" type="checkbox" />Remember this Hemmingway key on
              this Mac
            </label>
            <p id="writer-key-storage" class="fineprint">
              {{
                rememberHemmingway && vaultAvailable
                  ? 'Your Mac will store this key securely.'
                  : 'This key lasts for this app session.'
              }}
            </p>
          </template>
        </template>
        <template v-else-if="writerMethod === 'local'">
          <p v-if="boot?.writer.provider === 'mlx' && boot.writer.available" role="status">
            Hemmingway is ready. Rewrites run on this Mac without a writing fee.
          </p>
          <p v-else-if="boot?.writer.provider !== 'mlx'">
            Save this writing method to use an existing copy of Hemmingway or download it here.
          </p>
          <p v-else-if="!boot.writer.can_install">{{ boot.writer.status }}</p>
          <ModelDownload
            v-if="boot?.writer.can_install && (!boot.writer.available || installActive)"
            v-model="licenseAccepted"
            :state="install"
            :total-bytes="boot.writer.download_bytes"
            :active="installActive"
            :busy="installerBusy"
            :error="installerError"
            @start="installModel"
            @cancel="cancelInstall"
          />
          <details>
            <summary>Use an existing installation (advanced)</summary>
            <div class="detail-content">
              <label
                >Model folder<input
                  v-model="writerSettings.model_path"
                  spellcheck="false"
                  placeholder="Absolute path to the model folder"
              /></label>
              <label
                >Python interpreter (optional)<input
                  v-model="writerSettings.python_path"
                  spellcheck="false"
                  placeholder="Leave empty to use the bundled runtime"
              /></label>
              <p v-if="boot?.writer.provider === 'mlx'" class="fineprint">
                {{ boot.writer.license_notice }}
              </p>
            </div>
          </details>
        </template>
        <template v-else>
          <p>
            Use the address and model name from your writing service. It receives your text and sets
            its own fees.
          </p>
          <label
            >Endpoint base URL<input
              v-model="writerSettings.base_url"
              type="url"
              spellcheck="false"
              placeholder="http://127.0.0.1:1234/v1"
          /></label>
          <label
            >Model name<input
              v-model="writerSettings.model_name"
              spellcheck="false"
              placeholder="Provider model identifier"
          /></label>
          <label
            >Writing API key (if required)<input
              v-model="writerKey"
              type="password"
              autocomplete="off"
              autocapitalize="off"
              spellcheck="false"
          /></label>
          <button
            v-if="writerKey.trim()"
            class="button secondary"
            @click="connectKeys('writer')"
            :disabled="settingsBusy"
          >
            Connect writing key
          </button>
        </template>
        <div class="modal-actions">
          <button class="button secondary" @click="settingsOpen = false">Close</button>
          <button
            v-if="writerMethod === 'online' && !onlineKeyReady"
            class="button primary"
            @click="saveHemmingway"
            :disabled="settingsBusy || !writerKey.trim()"
          >
            {{ settingsBusy ? 'Connecting…' : 'Connect Hemmingway' }}
          </button>
          <button
            v-else-if="writerMethod !== 'online' && writerSettingsChanged"
            class="button primary"
            @click="saveWriter"
            :disabled="
              settingsBusy ||
              (writerMethod === 'custom' &&
                (!writerSettings.base_url?.trim() ||
                  !writerSettings.model_name?.trim() ||
                  !!writerKey.trim()))
            "
          >
            Save writer settings
          </button>
        </div>
      </section>
    </div>
  </div>
</template>
