<script setup lang="ts">
import { computed } from 'vue'
import type { ModelInstall } from '../types'

const props = defineProps<{
  state: ModelInstall | null
  totalBytes?: number
  active: boolean
  busy: boolean
  error: string
}>()
const accepted = defineModel<boolean>({ required: true })
defineEmits<{ start: []; cancel: [] }>()
const phase = computed(() => {
  if (props.state?.phase === 'verifying') return 'Checking the downloaded files…'
  return props.state?.downloaded_bytes ? 'Downloading Hemmingway…' : 'Preparing the download…'
})
const size = (bytes: number) => (bytes / 1e9).toFixed(1) + ' GB'
const total = computed(() => size(props.state?.total_bytes || props.totalBytes || 15153266845))
</script>

<template>
  <div class="model-download">
    <template v-if="active">
      <p role="status">{{ phase }}</p>
      <progress
        :value="state?.progress ?? undefined"
        max="1"
        aria-label="Model download progress"
      />
      <p class="fineprint">{{ size(state?.downloaded_bytes || 0) }} of {{ total }}</p>
      <button type="button" class="button secondary" :disabled="busy" @click="$emit('cancel')">
        Cancel download
      </button>
    </template>
    <template v-else>
      <p>
        The one-time download is {{ total }}. Your text stays on this Mac while Hemmingway rewrites
        it. Rewrites are free. Pangram charges separately when you request a scan.
      </p>
      <p v-if="state?.status === 'cancelled'" role="status">
        Download cancelled. You can resume it here.
      </p>
      <label class="checkbox-label">
        <input v-model="accepted" type="checkbox" />
        I understand this download is for noncommercial use.
      </label>
      <button
        type="button"
        class="button primary"
        :disabled="!accepted || busy"
        @click="$emit('start')"
      >
        {{
          state?.status === 'failed' || error
            ? 'Retry download'
            : state?.status === 'cancelled'
              ? 'Resume download'
              : 'Download local model'
        }}
      </button>
    </template>
    <p v-if="error || state?.error" class="notice error" role="alert">
      {{ error || state?.error }}
    </p>
  </div>
</template>
