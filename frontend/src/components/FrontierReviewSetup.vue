<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { X } from '@lucide/vue'
import { request, json } from '../api'
import type { JobRequest, Preview, ReviewCatalog, ReviewProvider, Scan, Version } from '../types'

const props = defineProps<{
  version: Version
  name: string
  scan: Scan
  initialBudget: string
  catalog?: ReviewCatalog
  pangramReady: boolean
}>()
const emit = defineEmits<{
  close: []
  connectPangram: []
  preview: [body: JobRequest, estimate: Preview]
}>()
const catalog = ref(props.catalog)
const provider = ref<ReviewProvider>('openai')
const names = { openai: 'OpenAI', anthropic: 'Anthropic' }
const keyPages = {
  openai: 'https://platform.openai.com/api-keys',
  anthropic: 'https://platform.claude.com/settings/keys',
}
const model = ref('')
const key = ref('')
const replacing = ref(false)
const budget = ref(props.initialBudget)
const pending = ref(false)
const error = ref('')
let mounted = true
const account = computed(() => catalog.value?.providers[provider.value])
const enteringKey = computed(() => !account.value?.configured || replacing.value)
const cap = computed(() => Math.round(Number(budget.value) * 100))
const ready = computed(
  () =>
    props.pangramReady &&
    !!model.value &&
    (!enteringKey.value || !!key.value.trim()) &&
    String(budget.value).trim() !== '' &&
    Number.isInteger(cap.value) &&
    cap.value >= 0 &&
    cap.value <= 100000,
)
watch(
  [provider, () => account.value?.models],
  () => {
    model.value = account.value?.models[0] || ''
    key.value = ''
    replacing.value = false
  },
  { immediate: true },
)
onMounted(async () => {
  if (catalog.value) return
  try {
    catalog.value = await request<ReviewCatalog>('/api/review-providers')
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  }
})
onBeforeUnmount(() => {
  mounted = false
  key.value = ''
})
async function openKeyPage(event: MouseEvent) {
  const bridge = window.proseDesktop
  if (!bridge?.openExternal) return
  event.preventDefault()
  try {
    await bridge.openExternal(keyPages[provider.value])
  } catch (e) {
    error.value = e instanceof Error ? e.message : String(e)
  }
}
async function preview() {
  if (!ready.value || pending.value) return
  pending.value = true
  error.value = ''
  try {
    if (enteringKey.value) {
      const updated = await request<ReviewCatalog>(
        '/api/review-credentials',
        json('PUT', { provider: provider.value, api_key: key.value.trim() }),
      )
      if (!mounted) return
      key.value = ''
      replacing.value = false
      if (catalog.value)
        catalog.value.providers[provider.value].configured =
          updated.providers[provider.value].configured
    }
    const body: JobRequest = {
      document_id: props.version.document_id,
      version_id: props.version.id,
      action: 'review_scan',
      model_selector: props.scan.model_selector,
      scan_original: false,
      max_attempts: 1,
      budget_cents: cap.value,
      review_provider: provider.value,
      review_model: model.value,
    }
    const estimate = await request<Preview>('/api/jobs/preview', json('POST', body))
    if (mounted) emit('preview', body, estimate)
  } catch (e) {
    if (mounted) error.value = e instanceof Error ? e.message : String(e)
  } finally {
    pending.value = false
  }
}
</script>
<template>
  <section class="modal" role="dialog" aria-modal="true" aria-labelledby="frontier-heading">
    <button
      class="icon-button modal-close"
      aria-label="Close factual review"
      @click="emit('close')"
    >
      <X :size="20" />
    </button>
    <h2 id="frontier-heading">Review facts and recheck</h2>
    <p>
      <strong>{{ name }} · {{ scan.label }}</strong>
    </p>
    <p>
      A second model compares this draft with your original. It can correct changes in meaning and
      flag claims that need an outside source.
    </p>
    <p v-if="error" class="notice error" role="alert">{{ error }}</p>
    <form @submit.prevent="preview" class="frontier-form">
      <label
        >Reviewer
        <select aria-label="Reviewer" v-model="provider" :disabled="pending">
          <option v-for="(name, id) in names" :key="id" :value="id">{{ name }}</option>
        </select>
      </label>
      <template v-if="enteringKey">
        <p>
          <a
            :href="keyPages[provider]"
            target="_blank"
            rel="noopener noreferrer"
            @click="openKeyPage"
            >Get {{ provider === 'openai' ? 'an OpenAI' : 'an Anthropic' }} API key</a
          >, then paste it below.
        </p>
        <label
          >{{ names[provider] }} API key
          <input
            v-model="key"
            :aria-label="names[provider] + ' API key'"
            type="password"
            autocomplete="off"
            autocapitalize="off"
            spellcheck="false"
            aria-describedby="review-key-storage"
            :disabled="pending"
          />
        </label>
        <p id="review-key-storage" class="fineprint">This key lasts for this app session.</p>
      </template>
      <p v-else>
        Your {{ names[provider] }} key is connected for this session.
        <button type="button" class="text-button" :disabled="pending" @click="replacing = true">
          Change key
        </button>
      </p>
      <details class="review-options">
        <summary>Change review model</summary>
        <label
          >Review model
          <select aria-label="Review model" v-model="model" :disabled="pending">
            <option v-for="m in account?.models" :key="m" :value="m">{{ m }}</option>
          </select>
        </label>
      </details>
      <label
        >Maximum Pangram charge ($)
        <input type="number" v-model="budget" step="0.01" min="0" max="1000" :disabled="pending" />
      </label>
      <p>
        {{ names[provider] }} receives the original and selected draft and bills you separately for
        up to two requests. Pangram can charge for one scan if the wording changes and passes the
        review. Unchanged text keeps its score.
      </p>
      <p v-if="!pangramReady" class="notice warning">
        Connect a Pangram key with access to the saved result’s detector before continuing.
        <button type="button" class="text-button" @click="emit('connectPangram')">
          Set up Pangram
        </button>
      </p>
      <div class="modal-actions">
        <button type="button" class="button secondary" @click="emit('close')">Cancel</button
        ><button type="submit" class="button primary" :disabled="!ready || pending">
          {{ pending ? 'Preparing preview…' : 'Review cost' }}
        </button>
      </div>
    </form>
  </section>
</template>
<style scoped>
.frontier-form {
  display: grid;
  gap: 14px;
}
.frontier-form p,
.frontier-form small {
  margin: 0;
  font-size: 13px;
  color: #50565e;
}
.frontier-form select,
.frontier-form input {
  width: 100%;
  min-width: 0;
}
.review-options label {
  margin-top: 8px;
}
.frontier-form .modal-actions {
  margin-top: 6px;
}
</style>
