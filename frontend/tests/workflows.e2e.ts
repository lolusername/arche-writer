/** Isolated UI contract tests. Every /api route is intercepted; no provider receives any text. */
import { test, expect, type Page } from '@playwright/test'
import type { DocumentRecord, Job, Version } from '../src/types'
const at = '2026-11-20T12:00:00Z'
const sourceText =
  'A transaction keeps the ticket update and its event log together. Either both changes happen, or neither does. This protects the history when an operation fails.'
function version(id: string, kind: Version['kind'] = 'original', text = sourceText): Version {
  return {
    id,
    document_id: 'd1',
    kind,
    html: `<p>${text}</p>`,
    text,
    text_sha256: `hash-${id}`,
    word_count: text.split(' ').length,
    created_at: at,
    provenance: { model: 'fixture-only' },
    quality: { warnings: [], missing_literals: [] },
    scans: [],
  }
}
async function fixture(
  page: Page,
  options: {
    cached?: boolean
    result?: boolean
    stale?: boolean
    writer?: string
    writerReady?: boolean
    structured?: boolean
    failStart?: boolean
    connected?: boolean
    failKey?: boolean
    empty?: boolean
    models?: string[]
    maxInputWords?: number
  } = {},
) {
  const original = version('v1'),
    draft = version(
      'v2',
      'rewrite',
      'Update the ticket and its event log in one transaction. If either change fails, roll them both back.',
    )
  if (options.structured)
    original.html =
      '<h2>Transaction notes</h2><p>' +
      sourceText +
      '</p><ul><li>Keep this list.</li></ul><pre><code class="language-sql">ROLLBACK;\n</code></pre>'
  if (options.result)
    draft.scans = [
      {
        id: 'scan1',
        version_id: 'v2',
        text_sha256: options.stale ? 'old-hash' : 'hash-v2',
        model_selector: 'pangram-4',
        label: 'Human',
        ai_fraction: 0,
        word_count: 25,
        estimated_cents: 10,
        cached: false,
        created_at: at,
        raw_response: {
          prediction_short: 'Human',
          windows: [{ label: 'Human', start_index: 0, end_index: 25 }],
        },
      },
    ]
  const doc: DocumentRecord = {
    id: 'd1',
    title: 'Transactions lesson',
    created_at: at,
    warnings: [],
    versions: options.result ? [original, draft] : [original],
  }
  const state = {
    doc,
    jobs: [] as Job[],
    posts: [] as { path: string; body: any }[],
    documents: !options.empty,
    connected: options.connected ?? true,
    officialWriter: false,
    installStatus: 'idle',
    reviewers: {
      providers: {
        openai: { configured: false, models: ['oa-fixture'] },
        anthropic: { configured: false, models: ['claude-fixture'] },
      },
    },
  }
  await page.route('**/api/**', async (route) => {
    const req = route.request(),
      path = new URL(req.url()).pathname,
      method = req.method()
    let body = null
    if (path === '/api/imports' && method === 'POST') {
      const form = await new Response(req.postDataBuffer(), {
        headers: { 'Content-Type': req.headers()['content-type'] },
      }).formData()
      const file = form.get('file')
      if (!file || typeof file === 'string') throw new Error('Expected a file upload')
      body = { title: file.name, text: await file.text() }
    } else if (method === 'POST' || method === 'PUT') {
      body = req.postDataJSON()
    }
    if (path === '/api/word-count') {
      const text = body.html.replace(/<[^>]*>/g, '').trim()
      return route.fulfill({ json: { word_count: text ? text.split(/\s+/).length : 0 } })
    }
    if (method === 'POST' || method === 'PUT') state.posts.push({ path, body })
    const respond = (value: unknown, status = 200) => route.fulfill({ status, json: value })
    if (path === '/api/bootstrap' || (path === '/api/hemmingway-setup' && method === 'POST')) {
      if (path === '/api/hemmingway-setup') state.officialWriter = true
      return respond({
        name: 'arche-writer',
        version: '0.1.1',
        frontier_review: state.reviewers,
        pangram: {
          configured: state.connected,
          models: state.connected ? options.models || ['default', 'pangram-4'] : [],
          balance: null,
        },
        writer: {
          provider: state.officialWriter ? 'openai_compatible' : options.writer || 'mlx',
          available:
            (options.writerReady ?? true) ||
            state.officialWriter ||
            state.installStatus === 'completed',
          status: 'Choose a model to start.',
          max_input_words: options.maxInputWords ?? 6000,
          model_name: 'Hemmingway',
          can_install: true,
          download_bytes: 15150000000,
        },
        settings: state.officialWriter
          ? {
              provider: 'openai_compatible',
              base_url: 'https://hemmingway.io/v1',
              model_name: 'hemmingway-1.5',
            }
          : {
              provider: options.writer || 'mlx',
              base_url:
                options.writer === 'openai_compatible' ? 'https://writer.example.invalid/v1' : '',
            },
      })
    }
    if (path === '/api/model-install' || path === '/api/model-install/cancel') {
      if (path.endsWith('/cancel')) state.installStatus = 'cancelled'
      else if (method === 'POST') state.installStatus = 'running'
      return respond({ status: state.installStatus, phase: state.installStatus, progress: 0.3 })
    }
    if (method === 'POST' && (path === '/api/documents' || path === '/api/imports')) {
      const saved = version('pasted-v1', 'original', body.text ?? body.html.replace(/<[^>]*>/g, ''))
      if (body.html) saved.html = body.html
      if (path === '/api/imports') doc.original_filename = body.title
      doc.title = body.title
      doc.versions = [saved]
      state.documents = true
      return respond(doc)
    }
    if (path === '/api/documents' && method === 'GET') {
      const docs = state.documents ? [doc] : []
      return respond(
        docs.map((d) => ({
          id: d.id,
          title: d.title,
          created_at: at,
          updated_at: at,
          word_count: d.versions[0].word_count,
          version_count: d.versions.length,
        })),
      )
    }
    if (path === '/api/documents/d1') return respond(doc)
    if (path === '/api/documents/d1/versions') {
      const edit = version(`edit-${doc.versions.length}`, 'edit', body.html.replace(/<[^>]*>/g, ''))
      edit.html = body.html
      doc.versions.push(edit)
      return respond(edit)
    }
    if (path === '/api/review-providers') return respond(state.reviewers)
    if (path === '/api/review-credentials' && method === 'PUT') {
      state.reviewers.providers[body.provider as 'openai' | 'anthropic'].configured = !!body.api_key
      return respond(state.reviewers)
    }
    if (path === '/api/jobs/preview')
      return respond({
        preview_id: 'p1',
        source_words: 30,
        estimated_cents: options.cached ? 0 : body.action === 'rewrite' ? 0 : 40,
        reserve_cents: options.cached ? 0 : body.action === 'rewrite' ? 0 : 44,
        max_scans: body.action === 'rewrite' ? 0 : 1,
        max_attempts: body.max_attempts,
        notes: ['Exact saved source and options are frozen.'],
        cached: !!options.cached,
        model_selector: 'fixture-model',
        writer_cost_note: options.writer === 'openai_compatible' || state.officialWriter
          ? 'The writer bills separately for each section and for checking the draft against the original.'
          : 'Local writing uses no inference API fees.',
      })
    if (path === '/api/credentials') {
      if (options.failKey)
        return respond({ detail: 'Pangram rejected this API key. Check it and try again.' }, 401)
      if (body.pangram_key) state.connected = true
      return respond({ configured: true })
    }
    if (path === '/api/jobs' && method === 'POST') {
      if (options.failStart)
        return respond(
          {
            detail:
              'The start response is uncertain. Retrieve the existing job before trying anything else.',
          },
          503,
        )
      const job: Job = {
        id: 'j1',
        document_id: 'd1',
        source_version_id: body.version_id,
        action: body.action,
        status: 'queued',
        phase: 'queued',
        message: 'Waiting to start',
        created_at: at,
        updated_at: at,
        attempt: 0,
        max_attempts: 1,
        spent_cents: 0,
        reserved_cents: body.approved_cents,
        result_version_ids: [],
        events: [],
      }
      state.jobs = [job]
      return respond(job)
    }
    if (path === '/api/jobs') return respond(state.jobs)
    return respond({ detail: `Unexpected UI test route: ${method} ${path}` }, 400)
  })
  await page.goto('/#token=ui-fixture-token')
  if (!options.empty) {
    await openSaved(page)
    await expect(page.getByRole('textbox', { name: 'Document text' })).toContainText(sourceText)
  } else await expect(page.getByRole('textbox', { name: 'Document text' })).toBeVisible()
  return state
}

async function openSaved(page: Page) {
  await page.getByRole('button', { name: 'Saved documents', exact: true }).click()
  await page.getByRole('button', { name: 'Transactions lesson' }).click()
}
const actions = { scan: 'Check', rewrite: 'Rewrite', rewrite_scan: 'Rewrite until Human' } as const

async function chooseAction(page: Page, action: keyof typeof actions) {
  const toggle = page.getByRole('button', { name: 'Change action' })
  if ((await toggle.getAttribute('aria-expanded')) === 'false') await toggle.click()
  await page.getByRole('radio', { name: actions[action], exact: true }).check()
}

test('requires a frozen preview and an explicit full-reservation approval', async ({ page }) => {
  const state = await fixture(page)
  await chooseAction(page, 'rewrite_scan')
  await page.getByRole('button', { name: 'Review cost', exact: true }).click()
  await expect(page.getByRole('dialog')).toBeVisible()
  await expect(page.getByText('Scan spending limit for this run')).toBeVisible()
  expect(state.posts.filter((p) => p.path === '/api/jobs')).toHaveLength(0)
  await page.getByRole('button', { name: 'Approve up to $0.44' }).click()
  await expect(page.getByRole('dialog')).toBeHidden()
  const paid = state.posts.filter((p) => p.path === '/api/jobs')
  expect(paid).toHaveLength(1)
  expect(paid[0].body.approved_cents).toBe(44)
  expect(paid[0].body.version_id).toBe('v1')
  expect(paid[0].body.preview_id).toBe('p1')
  expect(paid[0].body.idempotency_key).toBeTruthy()
  expect(paid[0].body.max_attempts).toBe(5)
  expect(paid[0].body.scan_original).toBe(true)
  for (const key of ['prompt', 'instructions', 'style', 'seed'])
    expect(paid[0].body).not.toHaveProperty(key)
  expect(paid[0].body.model_selector).toBe('pangram-4')
})

test('pasted text can start the automatic run with a budget and no writing controls', async ({
  page,
}) => {
  const state = await fixture(page, { empty: true, connected: true, writerReady: true })
  await page.getByRole('textbox', { name: 'Document text' }).fill(sourceText)
  await expect(
    page.getByRole('heading', { name: 'Rewrite until Human', exact: true }),
  ).toBeVisible()
  await page.getByText('More options', { exact: true }).click()
  await expect(page.getByRole('button', { name: /generate a draft/i })).toHaveCount(0)
  for (const label of ['Prompt', 'Additional instructions', 'Writing direction', 'Seed'])
    await expect(page.getByLabel(label, { exact: true })).toHaveCount(0)
  const budget = page.getByLabel('Maximum scan budget in dollars')
  await budget.fill('0.50')
  await page.getByRole('button', { name: 'Review cost', exact: true }).click()
  await expect(page.getByRole('dialog')).toBeVisible()
  expect(state.posts.map((p) => p.path)).toEqual(['/api/documents', '/api/jobs/preview'])
  await page.getByRole('button', { name: 'Approve up to $0.44' }).click()
  await expect(page.getByRole('dialog')).toBeHidden()
  const job = state.posts.at(-1)!
  expect(job.path).toBe('/api/jobs')
  expect(job.body).toMatchObject({
    action: 'rewrite_scan',
    budget_cents: 50,
    scan_original: true,
    max_attempts: 5,
  })
  for (const key of ['prompt', 'instructions', 'style', 'seed'])
    expect(job.body).not.toHaveProperty(key)
})

test('a Markdown paste previews the saved plain text before a scan', async ({ page }) => {
  const state = await fixture(page, { empty: true })
  const editor = page.getByRole('textbox', { name: 'Document text' })
  await page.route('**/api/paste', async (route) => {
    expect(route.request().postDataJSON().text).toContain('```text\n*em*\n```')
    await route.fulfill({
      json: {
        html: '<h1>Library note</h1><p>Return the <strong>projector</strong>.</p><pre><code>*em*</code></pre>',
        text: 'Library note\n\nReturn the projector.\n\n*em*',
      },
    })
  })
  await editor.focus()
  await editor.evaluate((el) => {
    const clipboardData = new DataTransfer()
    clipboardData.setData(
      'text/plain',
      '# Library note\n\nReturn the **projector**.\n\n```text\n*em*\n```',
    )
    el.dispatchEvent(
      new ClipboardEvent('paste', { clipboardData, bubbles: true, cancelable: true }),
    )
  })
  await expect(editor).toContainText('projector')
  await expect(editor.locator('h1')).toHaveText('Library note')
  await expect(editor.locator('pre code')).toHaveText('*em*')
  await expect(editor).not.toContainText('```')
  const plain = 'Library note\n\nReturn the projector.\n\n*em*'
  await page.route('**/api/documents', async (route) => {
    if (route.request().method() !== 'POST') return route.fallback()
    const body = route.request().postDataJSON()
    expect(body.html).toContain('Library note')
    expect(body.html).toContain('*em*')
    expect(body.html).not.toContain('<em>em</em>')
    const original = version('clean-paste', 'original', plain)
    original.html = body.html
    state.doc.versions = [original]
    state.documents = true
    await route.fulfill({ json: state.doc })
  })
  await chooseAction(page, 'scan')
  await page.getByRole('button', { name: 'Review cost' }).click()
  const dialog = page.getByRole('dialog')
  await dialog.getByText('Text for this run', { exact: true }).click()
  await expect(dialog.locator('pre')).toHaveText(plain)
  expect(state.posts.filter((p) => p.path === '/api/jobs')).toHaveLength(0)
})

test('a delayed Markdown paste stays ahead of later typing and can be undone alone', async ({
  page,
}) => {
  await fixture(page, { empty: true })
  const editor = page.getByRole('textbox', { name: 'Document text' })
  let release: () => void = () => {}
  const gate = new Promise<void>((resolve) => {
    release = resolve
  })
  await page.route('**/api/paste', async (route) => {
    await gate
    await route.fulfill({ json: { html: '<p><strong>blue</strong></p>', text: 'blue' } })
  })
  await editor.fill('The ')
  await editor.press('End')
  await editor.evaluate((el) => {
    const clipboardData = new DataTransfer()
    clipboardData.setData('text/plain', '**blue**')
    el.dispatchEvent(
      new ClipboardEvent('paste', { clipboardData, bubbles: true, cancelable: true }),
    )
  })
  await page.keyboard.type(' bag.')
  release()
  await expect(editor).toHaveText('The blue bag.')
  await expect(editor.locator('strong')).toHaveText('blue')
  await editor.press('ControlOrMeta+z')
  await expect(editor).toHaveText('The  bag.')
})

test('a legacy Markdown score stays attached to its version when a clean copy is previewed', async ({
  page,
}) => {
  const state = await fixture(page, { result: true })
  const legacy = state.doc.versions[1]
  legacy.requires_plain_text = true
  legacy.text = '**Return the projector.**'
  legacy.html = '<p><strong>Return the projector.</strong></p>'
  const working = version('plain-v2', 'plain', 'Return the projector.')
  working.parent_id = legacy.id
  await openSaved(page)
  await expect(page.locator('.score-card')).toContainText('Human')
  await page.route('**/api/jobs/preview', async (route) => {
    expect(route.request().postDataJSON().version_id).toBe(legacy.id)
    state.doc.versions.push(working)
    await route.fulfill({
      json: {
        preview_id: 'plain-preview',
        source_words: 3,
        estimated_cents: 5,
        reserve_cents: 6,
        max_attempts: 1,
        max_scans: 1,
        notes: [],
        cached: false,
        model_selector: 'pangram-4',
        working_version_id: working.id,
        source_normalized: true,
      },
    })
  })
  await page.getByRole('button', { name: 'Check plain text first' }).click()
  const dialog = page.getByRole('dialog')
  await expect(dialog).toContainText('This run uses a plain-text copy.')
  await dialog.getByText('Text for this run', { exact: true }).click()
  await expect(dialog.locator('pre')).toHaveText(working.text)
  await dialog.getByRole('button', { name: 'Close workflow preview' }).click()
  await expect(page.locator('.score-card')).toHaveCount(0)
  await expect(page.getByLabel('Select version to inspect')).toHaveValue(working.id)
  await page.getByLabel('Select version to inspect').selectOption(legacy.id)
  await expect(page.locator('.score-card')).toContainText('Human')
  expect(state.posts.filter((p) => p.path === '/api/jobs')).toHaveLength(0)
})

test('an affordable original-only preview is explicit before starting the run', async ({
  page,
}) => {
  const state = await fixture(page)
  await page.route('**/api/jobs/preview', (route) =>
    route.fulfill({
      json: {
        preview_id: 'baseline-only',
        source_words: 30,
        estimated_cents: 5,
        reserve_cents: 6,
        max_scans: 1,
        max_attempts: 0,
        budget_limited: true,
        cached: false,
        model_selector: 'pangram-4',
        notes: [],
        writer_cost_note: '',
      },
    }),
  )
  await page.getByLabel('Maximum scan budget in dollars').fill('0.06')
  await page.getByRole('button', { name: 'Review cost', exact: true }).click()
  const dialog = page.getByRole('dialog')
  await expect(dialog.getByText(/Only the original can be checked/)).toBeVisible()
  await expect(dialog.getByRole('button', { name: 'Approve up to $0.06' })).toBeEnabled()
  expect(state.posts.filter((p) => p.path === '/api/jobs')).toHaveLength(0)
})

test('rejects an insufficient cap and closes the preview with Escape', async ({ page }) => {
  const state = await fixture(page)
  await chooseAction(page, 'rewrite_scan')
  await page.getByRole('spinbutton', { name: 'Maximum scan budget in dollars' }).fill('0.40')
  await page.getByRole('button', { name: 'Review cost', exact: true }).click()
  await expect(page.getByRole('button', { name: 'Approve up to $0.44' })).toBeDisabled()
  await page.keyboard.press('Escape')
  await expect(page.getByRole('dialog')).toBeHidden()
  await expect(page.getByRole('button', { name: 'Review cost', exact: true })).toBeFocused()
  expect(state.posts.filter((p) => p.path === '/api/jobs')).toHaveLength(0)
})

test('preserves the original, creates an edit, and never inherits its candidate score', async ({
  page,
}) => {
  const state = await fixture(page, { result: true })
  await page.getByRole('tab', { name: 'Pangram', exact: true }).click()
  await expect(page.locator('.score-card strong')).toHaveText('Human')
  await page
    .getByRole('textbox', { name: 'Document text' })
    .fill('A changed explanation needs its own result.')
  await page.getByRole('button', { name: 'Save version', exact: true }).click()
  await page.getByLabel('Select version to inspect').selectOption('edit-2')
  await expect(page.getByText('This version hasn’t been checked.')).toBeVisible()
  await expect(page.locator('.score-card')).toHaveCount(0)
  expect(state.doc.versions[0].text).toBe(sourceText)
  expect(state.doc.versions).toHaveLength(3)
})

test('hides a provider score for a different text fingerprint', async ({ page }) => {
  await fixture(page, { result: true, stale: true })
  await page.getByRole('tab', { name: 'Pangram', exact: true }).click()
  await expect(page.getByText('This version hasn’t been checked.')).toBeVisible()
  await expect(page.locator('.score-card')).toHaveCount(0)
})

test('a cached scan has an accurate zero-cost action label', async ({ page }) => {
  const state = await fixture(page, { cached: true })
  await chooseAction(page, 'scan')
  await page.getByRole('button', { name: 'Review cost', exact: true }).click()
  await expect(page.getByRole('button', { name: 'Use cached result' })).toBeVisible()
  expect(state.posts.filter((p) => p.path === '/api/jobs')).toHaveLength(0)
})

test('a check opens the exact source result without a writer or rewrite tabs', async ({ page }) => {
  const state = await fixture(page, { writerReady: false })
  await chooseAction(page, 'scan')
  await expect(page.getByText(/Your selected text goes to Pangram for one check/)).toBeVisible()
  await page.getByRole('button', { name: 'Review cost', exact: true }).click()
  await expect(page.getByRole('dialog')).toContainText(
    'Pangram will check your selected text once.',
  )
  await page.getByRole('button', { name: 'Approve up to $0.44' }).click()
  await expect.poll(() => state.jobs.length).toBe(1)
  const source = state.doc.versions[0]
  source.scans.push({
    id: 'scan-only-result',
    version_id: source.id,
    text_sha256: source.text_sha256,
    model_selector: 'pangram-4',
    label: 'Mixed',
    ai_fraction: 0.4,
    word_count: source.word_count,
    estimated_cents: 5,
    cached: false,
    created_at: at,
    raw_response: { prediction_short: 'Mixed' },
  })
  Object.assign(state.jobs[0], { status: 'completed', updated_at: '2026-11-20T12:02:00Z' })
  await expect(page.locator('.score-card strong')).toHaveText('Mixed')
  await expect(page.getByRole('tab', { name: 'Changes' })).toBeHidden()
  await expect(page.getByRole('tab', { name: 'Rewrite' })).toBeHidden()
  expect(state.doc.versions).toHaveLength(1)
})

test('large imports can be preserved, but oversized rewrites cannot start', async ({ page }) => {
  const state = await fixture(page)
  await chooseAction(page, 'rewrite_scan')
  await page.getByRole('textbox', { name: 'Document text' }).fill('word '.repeat(6001))
  await expect(page.getByText(/Rewrites support up to 6,000 words/)).toBeVisible()
  await expect(page.getByRole('button', { name: 'Review cost', exact: true })).toBeDisabled()
  expect(state.posts.filter((p) => p.path === '/api/jobs/preview')).toHaveLength(0)
})

test('model downloads need acknowledgment; mobile has no horizontal overflow', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  const state = await fixture(page, { writerReady: false })
  await page.getByRole('button', { name: 'Writing settings', exact: true }).click()
  const dialog = page.getByRole('dialog')
  await expect(dialog.getByRole('button', { name: 'Download local model' })).toBeDisabled()
  await dialog.getByRole('checkbox', { name: /download is for noncommercial use/ }).check()
  await expect(dialog.getByRole('button', { name: 'Download local model' })).toBeEnabled()
  expect(state.posts.filter((p) => p.path === '/api/model-install')).toHaveLength(0)
  await page.screenshot({ path: 'qa/artifacts/mobile-settings.png', fullPage: true })
  await page.keyboard.press('Escape')
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(
    true,
  )
  await page.screenshot({ path: 'qa/artifacts/mobile-workspace.png', fullPage: true })
})

test('a new user can start and cancel the local download before adding a document or a key', async ({
  page,
}) => {
  const state = await fixture(page, { empty: true, connected: false, writerReady: false })
  await chooseAction(page, 'rewrite')
  await page.getByText('Download for this Mac', { exact: true }).click()
  const download = page.getByRole('button', { name: 'Download local model' })
  await expect(download).toBeDisabled()
  await expect(
    page.getByRole('button', { name: 'Use Hemmingway online', exact: true }),
  ).toBeVisible()
  await page.getByRole('checkbox', { name: /noncommercial use/i }).check()
  await download.click()
  await expect(page.getByRole('button', { name: 'Cancel download' })).toBeVisible()
  await page.getByRole('button', { name: 'Cancel download' }).click()
  await expect(page.getByRole('button', { name: 'Resume download' })).toBeVisible()
  expect(state.posts.map((p) => p.path)).toEqual([
    '/api/model-install',
    '/api/model-install/cancel',
  ])
})

test('official hosted setup asks only for the recipient key and requires an explicit save', async ({
  page,
}) => {
  const state = await fixture(page, { empty: true, connected: false, writerReady: false })
  await chooseAction(page, 'rewrite')
  await page.getByRole('button', { name: 'Use Hemmingway online', exact: true }).click()
  const save = page.getByRole('button', { name: 'Connect Hemmingway' })
  await expect(save).toBeDisabled()
  await expect(page.getByRole('link', { name: 'Get a Hemmingway API key' })).toHaveAttribute(
    'href',
    /^https:\/\/hemmingway\.io\/platform/,
  )
  await page.getByLabel('Hemmingway API key', { exact: true }).fill('fixture-writer-key')
  expect(state.posts).toEqual([])
  await save.click()
  await expect
    .poll(() => state.posts)
    .toEqual([{ path: '/api/hemmingway-setup', body: { writer_key: 'fixture-writer-key' } }])
  await expect(page.getByRole('button', { name: 'Connect Hemmingway' })).toHaveCount(0)
  await page.getByRole('button', { name: 'Writing settings', exact: true }).click()
  const settings = page.getByRole('dialog')
  await expect(settings.getByLabel('Writing method')).toHaveValue('online')
  await expect(
    settings.getByText('Your Hemmingway key is connected.', { exact: false }),
  ).toBeVisible()
  await expect(settings.getByLabel('Endpoint base URL')).toHaveCount(0)
  await expect(settings.getByLabel('Hemmingway API key', { exact: true })).toHaveCount(0)
  await settings.getByRole('button', { name: 'Change key' }).click()
  await expect(settings.getByLabel('Hemmingway API key', { exact: true })).toBeVisible()
  expect(state.posts).toHaveLength(1)
  expect(await page.evaluate(() => JSON.stringify([sessionStorage, localStorage]))).not.toContain(
    'fixture-writer-key',
  )
})

test('compatible writers are never described as free local inference', async ({ page }) => {
  await fixture(page, { writer: 'openai_compatible' })
  await chooseAction(page, 'rewrite')
  await expect(
    page.getByText(/Your text goes to writer\.example\.invalid for rewriting/),
  ).toBeVisible()
  await expect(
    page.getByText(/That service may charge for writing separately from any Pangram scans/),
  ).toBeVisible()
  await expect(page.getByText(/on this device with no writing fee/)).toBeHidden()
  await page.getByRole('button', { name: 'Review rewrite' }).click()
  const approval = page.getByRole('dialog')
  await expect(approval.getByText(/each section and for checking the draft/)).toBeVisible()
  await expect(approval.getByRole('button', { name: 'Start rewrite' })).toBeVisible()
})

test('candidate HTML cannot inject scripts or images into the result viewer', async ({ page }) => {
  const state = await fixture(page, { result: true })
  state.doc.versions[1].html =
    '<p>Safe candidate.</p><img src="bad" onerror="window.__injected=true"><script>window.__injected=true</script>'
  await openSaved(page)
  await page.getByRole('tab', { name: 'Rewrite', exact: true }).click()
  await expect(page.locator('.document-preview')).toHaveText('Safe candidate.')
  await expect(page.locator('.document-preview img,.document-preview script')).toHaveCount(0)
  expect(await page.evaluate(() => (window as any).__injected)).toBeUndefined()
  await page.screenshot({ path: 'qa/artifacts/desktop-workspace.png', fullPage: true })
})

test('normalizing imported lists and code does not create phantom edits or versions', async ({
  page,
}) => {
  const state = await fixture(page, { structured: true })
  await chooseAction(page, 'rewrite_scan')
  await expect(page.getByRole('button', { name: 'Save version', exact: true })).toBeDisabled()
  await expect(page.locator('.save-state')).toHaveText('All versions saved')
  await expect(page.locator('.tiptap pre code')).toHaveClass('language-sql')
  await page.getByRole('button', { name: 'Review cost', exact: true }).click()
  await expect(page.getByRole('dialog')).toBeVisible()
  expect(state.posts.filter((p) => p.path.includes('/versions'))).toHaveLength(0)
  expect(state.posts.find((p) => p.path === '/api/jobs/preview')?.body.version_id).toBe('v1')
  await page.keyboard.press('Escape')
  await expect(page.getByRole('dialog')).toBeHidden()
  await expect(page.getByRole('button', { name: 'Review cost', exact: true })).toBeFocused()
  await page.getByRole('textbox', { name: 'Document text' }).press('ControlOrMeta+End')
  await page.keyboard.type('A real edit.')
  await expect(page.getByRole('button', { name: 'Save version', exact: true })).toBeEnabled()
})

test('known literal blockers are visible above a long candidate', async ({ page }) => {
  const state = await fixture(page, { result: true })
  state.doc.versions[1].quality = {
    warnings: ['Required URL missing.'],
    missing_literals: ['https://example.org'],
    blockers: ['Required URL missing.'],
  }
  state.doc.versions[1].html = '<p>' + 'Long candidate paragraph. '.repeat(1000) + '</p>'
  await openSaved(page)
  await page.getByRole('tab', { name: 'Rewrite', exact: true }).click()
  await expect(page.getByText('Review required · scan blocked')).toBeVisible()
  const warning = await page.locator('.blocker-summary').boundingBox()
  const draft = await page.locator('.document-preview').boundingBox()
  expect(warning!.y).toBeLessThan(draft!.y)
})

test('failed starts show an actionable error inside the approval dialog and do not retry', async ({
  page,
}) => {
  const state = await fixture(page, { failStart: true })
  await chooseAction(page, 'rewrite_scan')
  await page.getByRole('button', { name: 'Review cost', exact: true }).click()
  await page.getByRole('button', { name: 'Approve up to $0.44' }).click()
  await expect(page.getByRole('dialog').getByRole('alert')).toContainText(
    'start response is uncertain',
  )
  expect(state.posts.filter((p) => p.path === '/api/jobs')).toHaveLength(1)
})

test('connecting a writing key keeps pending writer settings and stores no key in browser storage', async ({
  page,
}) => {
  const state = await fixture(page)
  await page.getByRole('button', { name: 'Writing settings', exact: true }).click()
  await expect(page.getByLabel('Endpoint base URL')).toHaveCount(0)
  await page.getByLabel('Writing method').selectOption('custom')
  await page.getByLabel('Endpoint base URL').fill('http://127.0.0.1:1234/v1')
  await page.getByLabel('Model name', { exact: true }).fill('local-test-model')
  await page.getByLabel('Writing API key (if required)').fill('test-only-secret')
  await page.getByRole('button', { name: 'Connect writing key' }).click()
  await expect(page.getByText('Connected. No paid scans were submitted.')).toBeVisible()
  await expect(page.getByLabel('Endpoint base URL')).toHaveValue('http://127.0.0.1:1234/v1')
  await expect(page.getByLabel('Model name', { exact: true })).toHaveValue('local-test-model')
  await expect(page.getByLabel('Writing API key (if required)')).toHaveValue('')
  expect(state.posts.filter((p) => p.path === '/api/credentials')).toHaveLength(1)
  expect(await page.evaluate(() => Object.keys(localStorage))).toEqual([])
  expect(await page.evaluate(() => JSON.stringify(sessionStorage))).not.toContain(
    'test-only-secret',
  )
})

test('desktop official links are dispatched through the restricted desktop bridge', async ({
  page,
}) => {
  await page.addInitScript(() => {
    ;(window as any).proseDesktop = {
      bootstrap: async () => ({ baseUrl: '', token: 'desktop-fixture-token' }),
      credentialsStatus: async () => ({
        available: false,
        saved: { pangram_key: false, writer_key: false },
      }),
      openExternal: async (url: string) => {
        ;(window as any).__opened = url
      },
    }
  })
  await fixture(page)
  await chooseAction(page, 'scan')
  await page.getByRole('button', { name: 'Change key' }).click()
  await page.getByRole('link', { name: 'Get a Pangram API key' }).click()
  expect(await page.evaluate(() => (window as any).__opened)).toBe('https://www.pangram.com/apikey')
})

test('a blocked candidate cannot be scanned by selecting it as the source', async ({ page }) => {
  const state = await fixture(page, { result: true })
  state.doc.versions[1].quality = {
    warnings: ['New numerical claims.'],
    missing_literals: [],
    added_literals: ['3000'],
    blockers: ['New numerical claims.'],
  }
  state.doc.versions[1].scans = []
  await openSaved(page)
  await expect(page.locator('.blocker-summary')).toContainText('New numbers or links: 3000')
  await page.getByRole('button', { name: 'Open in editor' }).click()
  await chooseAction(page, 'scan')
  await expect(page.getByRole('button', { name: 'Review cost', exact: true })).toBeDisabled()
  await expect(
    page.getByText(
      'This saved version has unresolved review flags. Correct the flagged issues and save a new version before scanning it.',
    ),
  ).toBeVisible()
  expect(state.posts.filter((p) => p.path === '/api/jobs/preview')).toHaveLength(0)
})

test('a fresh user sees the editor and default action before any account setup', async ({
  page,
}) => {
  await page.setViewportSize({ width: 1100, height: 900 })
  const state = await fixture(page, { connected: false, empty: true, writerReady: false })
  const editor = page.getByRole('textbox', { name: 'Document text' })
  await expect(page).toHaveTitle('arche-writer')
  await expect(
    page.getByRole('heading', { name: 'arche-writer', exact: true, level: 1 }),
  ).toBeVisible()
  await expect(editor).toBeInViewport()
  await expect(page.getByRole('button', { name: 'Upload a file' })).toBeInViewport()
  await expect(page.getByRole('heading', { name: actions.rewrite_scan })).toBeVisible()
  const toggle = page.getByRole('button', { name: 'Change action' })
  await expect(toggle).toHaveAttribute('aria-expanded', 'false')
  await expect(page.getByRole('radio')).toHaveCount(0)
  await toggle.click()
  await expect(page.getByRole('radio')).toHaveCount(3)
  await expect(page.getByRole('radio', { name: actions.rewrite_scan })).toBeChecked()
  for (const name of [actions.scan, actions.rewrite])
    await expect(page.getByRole('radio', { name, exact: true })).not.toBeChecked()
  await toggle.click()
  await expect(page.getByLabel('Pangram API key', { exact: true })).toBeHidden()
  await expect(page.getByRole('button', { name: 'Download local model' })).toBeHidden()
  await expect(page.getByRole('button', { name: 'Use Hemmingway online' })).toBeHidden()
  await expect(page.getByRole('dialog')).toHaveCount(0)
  await expect(page.getByRole('heading', { name: 'Results', exact: true })).toHaveCount(0)
  expect(state.posts).toHaveLength(0)
  await page.screenshot({ path: 'qa/artifacts/desktop-first-run.png', fullPage: true })
})

test('importing a text file needs no accounts and sends the file only to the local import handler', async ({
  page,
}) => {
  const state = await fixture(page, { connected: false, empty: true, writerReady: false })
  const chooser = page.waitForEvent('filechooser')
  await page.getByRole('button', { name: 'Upload a file' }).click()
  await (
    await chooser
  ).setFiles({
    name: 'class-notes.txt',
    mimeType: 'text/plain',
    buffer: Buffer.from(sourceText),
  })
  await expect(page.getByRole('textbox', { name: 'Document text' })).toHaveText(sourceText)
  await expect(page.getByText('class-notes.txt', { exact: true })).toBeVisible()
  expect(state.posts).toEqual([
    { path: '/api/imports', body: { title: 'class-notes.txt', text: sourceText } },
  ])
  await expect(page.getByLabel('Pangram API key', { exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Use Hemmingway online' })).toBeHidden()
})

test('an unconfigured user can change their mind without losing text or starting paid work', async ({
  page,
}) => {
  const state = await fixture(page, { connected: false, empty: true, writerReady: false })
  const editor = page.getByRole('textbox', { name: 'Document text' })
  const key = page.getByLabel('Pangram API key', { exact: true })
  const writer = page.getByRole('button', { name: 'Use Hemmingway online' })
  await editor.fill(sourceText)
  await chooseAction(page, 'scan')
  await expect(key).toBeVisible()
  await expect(writer).toBeHidden()
  await expect(page.getByRole('button', { name: 'Review cost', exact: true })).toBeHidden()
  await expect(page.getByLabel('Maximum attempts')).toBeHidden()
  await page.getByRole('radio', { name: 'Check', exact: true }).press('ArrowRight')
  await expect(page.getByRole('radio', { name: 'Rewrite', exact: true })).toBeChecked()
  await expect(key).toBeHidden()
  await expect(writer).toBeVisible()
  await expect(page.getByLabel('Maximum scan budget in dollars')).toBeHidden()
  await page.getByRole('radio', { name: 'Rewrite', exact: true }).press('ArrowRight')
  await expect(page.getByRole('radio', { name: 'Rewrite until Human', exact: true })).toBeChecked()
  await expect(key).toBeVisible()
  await expect(writer).toBeHidden()
  await expect(page.getByText('More options', { exact: true })).toBeHidden()
  await expect(page.getByLabel('Maximum scan budget in dollars')).toBeHidden()
  await expect(editor).toHaveText(sourceText)
  expect(state.posts).toEqual([])
})

test('first-time automatic setup moves from Pangram to writing to cost approval without losing the original', async ({
  page,
}) => {
  const state = await fixture(page, { connected: false, empty: true, writerReady: false })
  const editor = page.getByRole('textbox', { name: 'Document text' })
  const writer = page.getByRole('button', { name: 'Use Hemmingway online' })
  const review = page.getByRole('button', { name: 'Review cost', exact: true })
  await editor.fill(sourceText)
  await expect(writer).toBeHidden()
  await expect(review).toBeHidden()
  await page.getByLabel('Pangram API key', { exact: true }).fill('synthetic-pangram-key')
  await page.getByRole('button', { name: 'Connect key', exact: true }).click()
  await expect(writer).toBeFocused()
  await expect(review).toBeHidden()
  await writer.click()
  const setup = page.getByRole('dialog')
  await setup.getByLabel('Hemmingway API key', { exact: true }).fill('synthetic-writing-key')
  await setup.getByRole('button', { name: 'Connect Hemmingway' }).click()
  await expect(review).toBeFocused()
  await expect(editor).toHaveText(sourceText)
  await expect(page.getByLabel('Maximum scan budget in dollars')).toHaveValue('2.00')
  await review.click()
  await expect(page.getByRole('button', { name: 'Approve up to $0.44' })).toBeVisible()
  expect(state.posts.map((p) => p.path)).toEqual([
    '/api/credentials',
    '/api/hemmingway-setup',
    '/api/documents',
    '/api/jobs/preview',
  ])
})

test('keyboard navigation stays inside factual review and returns through both dialogs', async ({
  page,
}) => {
  await fixture(page, { result: true })
  const start = page.getByRole('button', { name: 'Review facts and recheck' })
  await start.click()
  await expect(page.locator('.workspace')).toHaveAttribute('inert', '')
  const dialog = page.getByRole('dialog')
  await dialog.getByLabel('OpenAI API key', { exact: true }).fill('synthetic-key')
  const price = dialog.getByRole('button', { name: 'Review cost' })
  await price.focus()
  await page.keyboard.press('Tab')
  await expect(dialog.getByRole('button', { name: 'Close factual review' })).toBeFocused()
  await page.keyboard.press('Shift+Tab')
  await expect(price).toBeFocused()
  await price.click()
  await expect(dialog).toHaveAccessibleName('Approve factual review and recheck')
  await page.keyboard.press('Escape')
  await expect(price).toBeFocused()
  await page.keyboard.press('Escape')
  await expect(start).toBeFocused()
})

test('a local rewrite preserves pasted text and exports its result after zero-scan approval', async ({
  page,
}) => {
  const state = await fixture(page, { connected: false, empty: true, writerReady: true })
  await page.getByRole('textbox', { name: 'Document text' }).fill(sourceText)
  await chooseAction(page, 'rewrite')
  await expect(page.getByLabel('Pangram API key', { exact: true })).toBeHidden()
  await expect(page.getByText(/on this device with no writing fee/)).toBeVisible()
  await page.getByRole('button', { name: 'Review rewrite' }).click()
  await expect(page.getByRole('button', { name: 'Start rewrite' })).toBeVisible()
  await expect(page.getByRole('dialog').getByText('Estimated scan cost')).toBeHidden()
  expect(state.posts.map((p) => p.path)).toEqual(['/api/documents', '/api/jobs/preview'])
  expect(state.doc.versions[0].text).toEqual(sourceText)
  await page.getByRole('button', { name: 'Start rewrite' }).click()
  await expect.poll(() => state.posts.at(-1)?.path).toBe('/api/jobs')
  expect(state.posts.at(-1)?.body).toMatchObject({
    action: 'rewrite',
    version_id: 'pasted-v1',
    approved_cents: 0,
    max_attempts: 1,
    scan_original: false,
  })
  const draft = version(
    'rewritten',
    'rewrite',
    'Write the ticket change and its event in one transaction.',
  )
  state.doc.versions.push(draft)
  Object.assign(state.jobs[0], {
    status: 'completed',
    stop_reason: 'rewrite_saved',
    result_version_ids: [draft.id],
    updated_at: '2026-11-20T12:02:00Z',
  })
  await expect(page.locator('.document-preview')).toHaveText(draft.text)
  await page.route('**/api/versions/rewritten/export?format=docx', (route) =>
    route.fulfill({
      body: Buffer.from('fixture document'),
      contentType: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    }),
  )
  const download = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Download Word' }).click()
  expect((await download).suggestedFilename()).toMatch(/\.docx$/)
  expect(state.doc.versions[0].text).toBe(sourceText)
  expect(state.posts.filter((post) => post.path === '/api/jobs')).toHaveLength(1)
})

test('connects the inline Pangram key without sending text or persisting secrets in browser storage', async ({
  page,
}) => {
  const state = await fixture(page, { connected: false })
  await chooseAction(page, 'scan')
  const key = page.getByLabel('Pangram API key', { exact: true })
  await expect(key).toHaveAttribute('type', 'password')
  await key.fill('test-only-pangram-secret')
  await page.getByRole('button', { name: 'Show API key' }).click()
  await expect(key).toHaveAttribute('type', 'text')
  await page.getByRole('button', { name: 'Hide API key' }).click()
  await expect(key).toHaveAttribute('type', 'password')
  await page.getByRole('button', { name: 'Connect key', exact: true }).click()
  await expect(page.getByText('Pangram connected', { exact: true })).toBeVisible()
  await expect(key).toHaveCount(0)
  expect(state.posts).toEqual([
    { path: '/api/credentials', body: { pangram_key: 'test-only-pangram-secret' } },
  ])
  await page.getByRole('button', { name: 'Change key' }).click()
  await expect(key).toHaveValue('')
  await expect(key).toHaveAttribute('type', 'password')
  expect(await page.evaluate(() => Object.keys(localStorage))).toEqual([])
  expect(await page.evaluate(() => JSON.stringify(sessionStorage))).not.toContain(
    'test-only-pangram-secret',
  )
})

test('failed replacement keeps the existing connection and preserves the editable key', async ({
  page,
}) => {
  const state = await fixture(page, { failKey: true })
  await chooseAction(page, 'scan')
  await page.getByRole('button', { name: 'Change key' }).click()
  await page.getByLabel('Pangram API key', { exact: true }).fill('test-only-invalid-key')
  await page.getByRole('button', { name: 'Connect key', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('Pangram rejected this API key')
  await expect(page.locator('.connection-status')).toHaveText('Connected')
  await expect(page.getByLabel('Pangram API key', { exact: true })).toHaveValue(
    'test-only-invalid-key',
  )
  await page.getByRole('button', { name: 'Cancel', exact: true }).click()
  await expect(page.getByText('Pangram connected', { exact: true })).toBeVisible()
  expect(state.posts.filter((p) => p.path.startsWith('/api/jobs'))).toHaveLength(0)
})

test('desktop session connection remains clear if encrypted storage fails', async ({ page }) => {
  await page.addInitScript(() => {
    ;(window as any).proseDesktop = {
      bootstrap: async () => ({ baseUrl: '', token: 'desktop-fixture-token' }),
      credentialsStatus: async () => ({
        available: true,
        saved: { pangram_key: false, writer_key: false },
      }),
      saveCredentials: async (credentials: Record<string, string>) => {
        await fetch('/api/credentials', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(credentials),
        })
        return {
          available: true,
          saved: { pangram_key: false, writer_key: false },
          connected: true,
          remembered: false,
          message:
            'Connected for this session, but the key could not be remembered. Previously saved keys are unchanged.',
        }
      },
    }
  })
  await fixture(page, { connected: false })
  await chooseAction(page, 'scan')
  await page.getByLabel('Pangram API key', { exact: true }).fill('test-only-desktop-secret')
  await page.getByRole('checkbox', { name: 'Remember this key securely on this device' }).check()
  await page.getByRole('button', { name: 'Connect key', exact: true }).click()
  await expect(page.getByText('Pangram connected', { exact: true })).toBeVisible()
  await expect(
    page.getByRole('status').filter({ hasText: 'key could not be remembered' }),
  ).toBeVisible()
  await expect(page.getByLabel('Pangram API key', { exact: true })).toHaveCount(0)
  expect(
    await page.evaluate(() => JSON.stringify(localStorage) + JSON.stringify(sessionStorage)),
  ).not.toContain('test-only-desktop-secret')
})

for (const savedKey of ['writer_key', 'pangram_key'] as const) {
  test(`can forget a stored ${savedKey} when Pangram is disconnected`, async ({ page }) => {
    await page.addInitScript((savedKey) => {
      let cleared = false
      ;(window as any).proseDesktop = {
        bootstrap: async () => ({ baseUrl: '', token: 'desktop-fixture-token' }),
        credentialsStatus: async () => ({
          available: true,
          saved: {
            pangram_key: savedKey === 'pangram_key' && !cleared,
            writer_key: savedKey === 'writer_key' && !cleared,
          },
        }),
        forgetCredentials: async () => {
          cleared = true
          return { available: true, saved: { pangram_key: false, writer_key: false } }
        },
      }
    }, savedKey)
    await fixture(page, { empty: true, connected: false })
    await page.getByRole('button', { name: 'Writing settings' }).click()
    await page.getByRole('button', { name: 'Clear all API keys' }).click()
    await expect(page.getByRole('status').filter({ hasText: 'API keys cleared.' })).toBeVisible()
    const status = await page.evaluate(() => window.proseDesktop!.credentialsStatus!())
    expect(status.saved[savedKey]).toBe(false)
  })
}

test('unsupported detector pricing is visible before any preview or scan', async ({ page }) => {
  const state = await fixture(page, { models: ['default'] })
  await chooseAction(page, 'scan')
  await expect(page.getByRole('alert')).toContainText(
    'A safe cost preview is only available for Pangram 4',
  )
  await expect(page.getByRole('button', { name: 'Review cost', exact: true })).toBeDisabled()
  expect(state.posts).toHaveLength(0)
  await chooseAction(page, 'rewrite')
  await expect(page.getByRole('button', { name: 'Review rewrite' })).toBeEnabled()
})

test('new text preserves an edited source and the original document', async ({ page }) => {
  const state = await fixture(page)
  await page
    .getByRole('textbox', { name: 'Document text' })
    .fill('An edited explanation saved before starting another document.')
  await page.getByRole('button', { name: 'New text', exact: true }).click()
  await expect(page.getByRole('textbox', { name: 'Document text' })).toBeEmpty()
  expect(state.doc.versions).toHaveLength(2)
  expect(state.doc.versions[0].text).toBe(sourceText)
  await openSaved(page)
  await page.getByText('Versions & export', { exact: true }).click()
  await page.getByLabel('Select saved source version').selectOption('edit-1')
  await expect(page.getByRole('textbox', { name: 'Document text' })).toHaveText(
    'An edited explanation saved before starting another document.',
  )
})

test('completed loops retain the specific stop reason without claiming Human', async ({ page }) => {
  const state = await fixture(page)
  await chooseAction(page, 'rewrite_scan')
  await page.getByRole('button', { name: 'Review cost', exact: true }).click()
  await page.getByRole('button', { name: 'Approve up to $0.44' }).click()
  Object.assign(state.jobs[0], {
    status: 'completed',
    stop_reason: 'stalled',
    attempt: 2,
    max_attempts: 3,
    message: 'Stopped because two attempts did not improve the detector result.',
    updated_at: '2026-11-20T12:01:00Z',
    spent_cents: 20,
    reserved_cents: 22,
  })
  await expect(page.locator('.job-status-panel')).toContainText('Finished')
  await expect(page.locator('.job-status-panel')).toContainText(
    'Stopped because two attempts did not improve',
  )
  await expect(page.locator('.job-status-panel')).toContainText('Estimated scan spend $0.20')
  await expect(page.locator('.job-status-panel')).not.toContainText('Human')
  await expect(page.locator('.job-status-panel')).not.toContainText('Success')
})

for (const [description, status, canRetrieve] of [
  ['an interrupted rewrite', 'interrupted', false],
  ['a scan with no saved task ID', 'uncertain', false],
  ['a scan with a saved task ID', 'uncertain', true],
] as const) {
  test(`recovery action for ${description}`, async ({ page }) => {
    const state = await fixture(page)
    state.jobs.push({
      id: 'recovery-fixture',
      status,
      action: status === 'interrupted' ? 'rewrite' : 'scan',
      can_retrieve_result: canRetrieve,
      document_id: 'd1',
      source_version_id: 'v1',
      phase: status,
      message: 'Stopped',
      created_at: at,
      updated_at: at,
      attempt: 0,
      max_attempts: 1,
      spent_cents: 0,
      reserved_cents: 0,
      result_version_ids: [],
      events: [],
    })
    await page.reload()
    await openSaved(page)
    await expect(page.locator('.job-status-panel')).toContainText(status)
    const retrieve = page.getByRole('button', { name: 'Retrieve submitted result' })
    await expect(retrieve).toHaveCount(canRetrieve ? 1 : 0)
  })
}

test('after a regression the results open on the best scored rewrite, including when reopened', async ({
  page,
}) => {
  const state = await fixture(page, { result: true })
  const best = state.doc.versions[1]
  best.scans[0].label = 'Mixed'
  best.scans[0].raw_response.prediction_short = 'Mixed'
  const worse = version('v3', 'rewrite', 'The last rewrite scored worse than the previous draft.')
  worse.scans.push({
    ...best.scans[0],
    label: 'AI',
    version_id: worse.id,
    text_sha256: worse.text_sha256,
  })
  await page.getByRole('button', { name: 'Review cost', exact: true }).click()
  await page.getByRole('button', { name: 'Approve up to $0.44' }).click()
  state.doc.versions.push(worse)
  Object.assign(state.jobs[0], {
    status: 'completed',
    updated_at: '2026-11-20T12:02:00Z',
    result_version_ids: [best.id, worse.id],
    best_version_id: best.id,
  })
  await expect(page.locator('.score-card strong')).toHaveText('Mixed')
  await expect(page.getByRole('combobox', { name: 'Select version to inspect' })).toHaveValue(
    best.id,
  )
  await openSaved(page)
  await expect(page.getByRole('combobox', { name: 'Select version to inspect' })).toHaveValue(
    best.id,
  )
  await page.getByRole('tab', { name: 'Rewrite', exact: true }).click()
  await expect(page.locator('.document-preview')).toHaveText(best.text)
})

test('mobile first run has one continuous workflow without horizontal overflow', async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await fixture(page, { connected: false, empty: true })
  await expect(page.locator('h1')).toHaveCount(1)
  await expect(page.getByRole('textbox', { name: 'Document text' })).toBeInViewport()
  await expect(page.getByRole('heading', { name: actions.rewrite_scan })).toBeInViewport()
  await expect(page.getByRole('button', { name: 'Change action' })).toHaveAttribute(
    'aria-expanded',
    'false',
  )
  await expect(page.getByRole('radio')).toHaveCount(0)
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(
    true,
  )
  await page.screenshot({ path: 'qa/artifacts/mobile-first-run.png', fullPage: true })
})

test('factual review is optional, has its own approval, and shows the corrected score after a downgrade', async ({
  page,
}) => {
  const state = await fixture(page, { result: true })
  await expect(
    page.getByRole('heading', { name: 'Rewrite until Human', exact: true }),
  ).toBeVisible()
  await expect(page.getByLabel('Review model')).toHaveCount(0)
  await page.getByRole('tab', { name: 'Pangram' }).click()
  await page.getByRole('button', { name: 'Review facts and recheck' }).click()
  let dialog = page.getByRole('dialog')
  await expect(dialog).toContainText('Rewrite 1 · Human')
  await expect(dialog.getByRole('link', { name: 'Get an OpenAI API key' })).toHaveAttribute(
    'href',
    'https://platform.openai.com/api-keys',
  )
  await dialog.getByLabel('Reviewer', { exact: true }).selectOption('anthropic')
  await expect(dialog.getByRole('link', { name: 'Get an Anthropic API key' })).toHaveAttribute(
    'href',
    'https://platform.claude.com/settings/keys',
  )
  await expect(dialog.getByLabel('Review model')).toBeHidden()
  await expect(dialog.getByLabel('Review model')).toHaveValue('claude-fixture')
  await expect(dialog.getByRole('button', { name: 'Review cost', exact: true })).toBeDisabled()
  await dialog.getByLabel('Anthropic API key').fill('test-review-key')
  await dialog.getByLabel('Maximum Pangram charge ($)', { exact: true }).fill('0.50')
  await dialog.getByRole('button', { name: 'Review cost', exact: true }).click()
  await expect(dialog).toHaveAccessibleName('Approve factual review and recheck')
  await expect(dialog).toContainText('pays these fees separately')
  await expect(dialog).not.toContainText('Hemmingway')
  expect(state.posts.filter(({ path }) => path === '/api/jobs')).toHaveLength(0)
  expect(state.posts.at(-2)).toEqual({
    path: '/api/review-credentials',
    body: { provider: 'anthropic', api_key: 'test-review-key' },
  })
  expect(state.posts.at(-1)?.body).toMatchObject({
    action: 'review_scan',
    version_id: 'v2',
    budget_cents: 50,
    review_model: 'claude-fixture',
    review_provider: 'anthropic',
    model_selector: 'pangram-4',
  })
  const prior = state.doc.versions[1]
  await dialog.getByRole('button', { name: 'Go back' }).click()
  await expect(dialog.getByLabel('Review model')).toHaveValue('claude-fixture')
  await expect(dialog.getByLabel('Anthropic API key')).toHaveCount(0)
  await dialog.getByRole('button', { name: 'Review cost', exact: true }).click()
  await dialog.getByRole('button', { name: 'Approve review and recheck' }).click()
  await expect(page.getByRole('dialog')).toHaveCount(0)
  const body = state.posts.filter(({ path }) => path === '/api/jobs').at(-1)!.body
  expect(body).toMatchObject({ version_id: 'v2', review_provider: 'anthropic', approved_cents: 44 })
  expect(JSON.stringify(body)).not.toContain('test-review-key')
  expect(
    await page.evaluate(() => JSON.stringify({ ...localStorage, ...sessionStorage })),
  ).not.toContain('test-review-key')
  const after = version('frontier-result', 'rewrite', 'Updated explanation of transactions.')
  after.parent_id = prior.id
  after.scans = [
    {
      ...prior.scans[0],
      id: 'rescan',
      version_id: after.id,
      text_sha256: after.text_sha256,
      label: 'Mixed',
      ai_fraction: 0.4,
    },
  ]
  after.scans.push({
    ...after.scans[0],
    id: 'other-detector',
    model_selector: 'other-detector',
    label: 'AI',
  })
  const review = {
    provider: 'anthropic',
    model: 'claude-fixture',
    source_version_id: prior.id,
    original_version_id: 'v1',
    verified: true,
    previous_scan_id: prior.scans[0].id,
    corrected_scan_id: 'rescan',
    edits: [
      {
        before: 'roll them both back',
        after: 'roll the transaction back',
        reason: 'Clarifies the transaction boundary.',
        evidence: 'one transaction',
      },
    ],
    issues: [],
    calls: [{}, {}],
  }
  after.provenance = { strategy: 'frontier_review', frontier_review: review }
  state.doc.versions.push(after)
  Object.assign(state.jobs[0], {
    action: 'review_scan',
    source_version_id: prior.id,
    status: 'completed',
    updated_at: '2027-01-01T12:01:00Z',
    result_version_ids: [after.id],
    reviewed_version_id: after.id,
    best_version_id: prior.id,
    stop_reason: 'review_scored',
    frontier_review: review,
  })
  await expect(page.locator('.score-card strong')).toHaveText('Mixed')
  const report = page.getByRole('region', { name: 'Factual review' })
  await expect(report).toContainText('Before review: Human')
  await expect(report).toContainText('Corrected text: Mixed')
  await report.locator('summary').click()
  await expect(report).toContainText('Clarifies the transaction boundary.')
  await openSaved(page)
  await expect(page.getByLabel('Select version to inspect')).toHaveValue(after.id)
  await expect(page.locator('.score-card strong')).toHaveText('Mixed')
  await page.getByLabel('Select version to inspect').selectOption(prior.id)
  await expect(page.locator('.score-card strong')).toHaveText('Human')
})

test('an unresolved review opens the corrected text without borrowing the earlier Human score', async ({
  page,
}) => {
  const state = await fixture(page, { result: true })
  const before = state.doc.versions[1],
    after = version('unverified', 'rewrite', 'An assertion requiring another source.')
  after.parent_id = before.id
  const review = {
    provider: 'openai' as const,
    model: 'oa-fixture',
    source_version_id: before.id,
    original_version_id: 'v1',
    verified: false,
    edits: [],
    issues: [{ claim: 'The rate doubled.', reason: 'The supplied original gives no rate.' }],
    calls: [{}],
  }
  after.provenance = { strategy: 'frontier_review', frontier_review: review }
  state.doc.versions.push(after)
  state.jobs = [
    {
      id: 'prior-review',
      action: 'review_scan',
      status: 'completed',
      phase: 'completed',
      message: 'Needs attention',
      source_version_id: before.id,
      document_id: 'd1',
      attempt: 1,
      max_attempts: 1,
      spent_cents: 0,
      reserved_cents: 0,
      events: [],
      created_at: at,
      updated_at: at,
      result_version_ids: [after.id],
      reviewed_version_id: after.id,
      best_version_id: before.id,
      frontier_review: review,
    },
  ]
  await page.reload()
  await openSaved(page)
  await expect(page.getByLabel('Select version to inspect')).toHaveValue(after.id)
  await expect(page.getByRole('region', { name: 'Factual review' })).toContainText(
    'Needs attention',
  )
  await expect(page.getByRole('region', { name: 'Factual review' })).toContainText(
    'The supplied original gives no rate.',
  )
  await expect(page.locator('.score-card')).toHaveCount(0)
  await expect(page.getByText('This version hasn’t been checked.')).toBeVisible()
})

test('opening a saved score focuses the result and uses only a reported Human fraction', async ({
  page,
}) => {
  const state = await fixture(page, { result: true })
  const score = page.locator('.score-card')
  await expect(page.getByRole('heading', { name: 'Results', exact: true })).toBeFocused()
  await expect(score.locator('strong')).toHaveText('Human')
  await expect(score).not.toContainText('%')
  const savedScan = state.doc.versions[1].scans[0]
  savedScan.raw_response.fraction_human = 0.73
  savedScan.raw_response.fraction_ai_assisted = 0.27
  await openSaved(page)
  await expect(score).toContainText('73.0% of this text')
  await expect(page.getByText('Full Pangram response', { exact: true })).toBeHidden()
  await page.getByText('Scan details', { exact: true }).click()
  await page.getByText('Full Pangram response', { exact: true }).click()
  await expect(page.locator('pre').filter({ hasText: 'fraction_ai_assisted' })).toBeVisible()
  await page.getByRole('tab', { name: 'Pangram', exact: true }).focus()
  await page.keyboard.press('ArrowLeft')
  await expect(page.getByRole('tab', { name: 'Changes' })).toBeFocused()
  await page.keyboard.press('End')
  await expect(page.getByRole('tab', { name: 'Pangram', exact: true })).toHaveAttribute(
    'aria-selected',
    'true',
  )
  expect(state.posts.filter((request) => request.path.startsWith('/api/jobs'))).toHaveLength(0)
})

test('uses the service count and advertised rewrite limit for unsaved text', async ({ page }) => {
  const state = await fixture(page, { maxInputWords: 7, empty: true })
  await page.route('**/api/word-count', async (route) => {
    expect(route.request().postDataJSON().html).toContain('art/design')
    await route.fulfill({ json: { word_count: 8 } })
  })
  await page.getByRole('textbox', { name: 'Document text' }).fill('art/design '.repeat(4))
  await expect(page.getByRole('alert')).toContainText(
    'This text has 8 words. Rewrites support up to 7',
  )
  await expect(page.getByRole('button', { name: 'Review cost' })).toBeDisabled()
  expect(state.posts).toHaveLength(0)
})

test('keeps version names stable across mixed edit history and review dialogs', async ({
  page,
}) => {
  const state = await fixture(page, { result: true })
  state.doc.versions.splice(1, 0, version('manual-edit', 'edit'))
  const reviewed = version('reviewed', 'rewrite')
  reviewed.provenance = { strategy: 'frontier_review' }
  state.doc.versions.push(reviewed)
  await openSaved(page)
  await page.getByText('Versions & export', { exact: true }).click()
  const source = page.getByLabel('Select saved source version')
  await expect(source.locator('option[value="v2"]')).toHaveText('Rewrite 1')
  await expect(source.locator('option[value="reviewed"]')).toHaveText('Reviewed version 1')
  await page.getByRole('tab', { name: 'Rewrite', exact: true }).click()
  await expect(
    page.getByLabel('Select rewrite candidate').locator('option[value="v2"]'),
  ).toContainText('Rewrite 1')
  await page.getByRole('tab', { name: 'Pangram' }).click()
  const results = page.getByLabel('Select version to inspect')
  await expect(results.locator('option[value="v2"]')).toContainText('Rewrite 1')
  await results.selectOption('v2')
  await page.getByRole('button', { name: 'Review facts and recheck' }).click()
  await expect(page.getByRole('dialog')).toContainText('Rewrite 1 · Human')
})

test('requires separate permission to remember each service key', async ({ page }) => {
  await page.addInitScript(() => {
    const remembered: string[] = []
    Object.assign(window, { remembered })
    window.proseDesktop = {
      bootstrap: async () => ({ baseUrl: '', token: 'desktop-fixture-token' }),
      credentialsStatus: async () => ({
        available: true,
        saved: { pangram_key: false, writer_key: false },
      }),
      saveCredentials: async (credentials) => {
        remembered.push(...Object.keys(credentials).filter((field) => field.endsWith('_key')))
        await fetch('/api/credentials', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(credentials),
        })
        return { connected: true, remembered: true }
      },
    }
  })
  const state = await fixture(page, { connected: false, writer: 'openai_compatible' })
  await page.getByLabel('Pangram API key', { exact: true }).fill('fixture-detector')
  await page.getByRole('checkbox', { name: 'Remember this key securely on this device' }).check()
  await page.getByRole('button', { name: 'Connect key', exact: true }).click()
  await expect(page.getByText('Pangram connected', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Writing settings' }).click()
  const dialog = page.getByRole('dialog')
  const optIn = dialog.getByRole('checkbox', {
    name: 'Remember this writing service key on this Mac',
  })
  const key = dialog.getByLabel('Writing API key (if required)')
  const connect = dialog.getByRole('button', { name: 'Connect writing key' })
  await expect(optIn).not.toBeChecked()
  await key.fill('fixture-session-only')
  await connect.click()
  await expect(key).toHaveValue('')
  expect(state.posts.at(-1)?.body).toMatchObject({
    writer_key: 'fixture-session-only',
    writer_base_url: 'https://writer.example.invalid/v1',
  })
  expect(await page.evaluate(() => Reflect.get(window, 'remembered'))).toEqual(['pangram_key'])
  await key.fill('fixture-persisted')
  await optIn.check()
  await connect.click()
  await expect(key).toHaveValue('')
  await expect(optIn).not.toBeChecked()
  expect(await page.evaluate(() => Reflect.get(window, 'remembered'))).toEqual([
    'pangram_key',
    'writer_key',
  ])
})

test('Undo in a new document cannot restore text from the previous document', async ({ page }) => {
  await page.clock.install()
  await fixture(page, { empty: true })
  const editor = page.getByRole('textbox', { name: 'Document text' })
  await editor.fill('Confidential meeting notes for the first document.')
  await page.getByRole('button', { name: 'Save version', exact: true }).click()
  await expect(page.locator('.save-state')).toHaveText('All versions saved')
  await page.clock.fastForward(1000)
  await page.getByRole('button', { name: 'New text', exact: true }).click()
  await expect(editor).toHaveText('')
  await editor.press('ControlOrMeta+z')
  await expect(editor).toHaveText('')
  await expect(page.getByRole('button', { name: 'Save version' })).toHaveCount(0)
})

test('saving preserves Undo while switching saved versions starts a fresh history', async ({
  page,
}) => {
  await page.clock.install()
  await fixture(page)
  const editor = page.getByRole('textbox', { name: 'Document text' })
  await editor.press('ControlOrMeta+End')
  await page.keyboard.insertText(' Additional details for the second version.')
  await page.getByRole('button', { name: 'Save version', exact: true }).click()
  await expect(page.locator('.save-state')).toHaveText('All versions saved')
  await editor.press('ControlOrMeta+z')
  await expect(editor).toHaveText(sourceText)
  await editor.press('ControlOrMeta+Shift+z')
  await expect(editor).toContainText('Additional details')
  await page.clock.fastForward(1000)
  await page.getByText('Versions & export', { exact: true }).click()
  await page.getByLabel('Select saved source version').selectOption('v1')
  await expect(editor).toHaveText(sourceText)
  await editor.press('ControlOrMeta+z')
  await expect(editor).toHaveText(sourceText)
})
