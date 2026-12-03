<script setup lang="ts">
import { computed } from 'vue'
import { LoaderCircle, X } from '@lucide/vue'
import { money, previewApproval } from '../domain'
import type { JobRequest, Preview } from '../types'

const props = defineProps<{
  preview: Preview
  previewRequest: JobRequest
  workingText?: string
  previewError: string
  submitting: boolean
  writerDestination: string
  onlineWriter: boolean
}>()
const emit = defineEmits<{ close: []; approve: [] }>()
const fitsBudget = computed(() => previewApproval(props.preview, props.previewRequest.budget_cents))
</script>

<template>
  <div class="modal-backdrop" @click.self="!submitting && emit('close')">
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
        @click="emit('close')"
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
      <p v-if="preview.source_normalized">
        This run uses a plain-text copy. The earlier version is available in Versions &amp; export.
      </p>
      <details v-if="workingText">
        <summary>Text for this run</summary>
        <pre>{{ workingText }}</pre>
      </details>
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
        v-if="preview.budget_limited && fitsBudget && !preview.max_attempts"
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
      <p v-if="previewRequest.action === 'rewrite' && onlineWriter">
        {{ preview.writer_cost_note }}
      </p>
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
      <p v-if="!fitsBudget" class="notice error" role="alert">
        The estimated total with its buffer exceeds your scan budget. Go back to raise the budget or
        check less text.
      </p>
      <div class="modal-actions">
        <button class="button secondary" :disabled="submitting" @click="emit('close')">
          Go back</button
        ><button
          class="button primary"
          :disabled="submitting || !fitsBudget"
          @click="emit('approve')"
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
</template>
