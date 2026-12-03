import { computed, ref, watch, type Ref } from 'vue'
import { json, request } from './api'

/** Unsaved rich text must be counted in the same Markdown form that the local service scans. */
export function useEditorWordCount(unsavedHtml: Ref<string>, savedCount: Ref<number>) {
  const measured = ref<number | null>(null)
  const unavailable = ref(false)
  watch(
    unsavedHtml,
    (html, _previous, onCleanup) => {
      measured.value = null
      unavailable.value = false
      if (!html) return
      const controller = new AbortController()
      const timer = setTimeout(async () => {
        try {
          const result = await request<{ word_count: number }>('/api/word-count', {
            ...json('POST', { html }),
            signal: controller.signal,
          })
          if (!controller.signal.aborted) measured.value = result.word_count
        } catch {
          if (!controller.signal.aborted) unavailable.value = true
        }
      }, 250)
      onCleanup(() => {
        clearTimeout(timer)
        controller.abort()
      })
    },
    { flush: 'sync' },
  )
  const wordCount = computed(() => (unsavedHtml.value ? measured.value : savedCount.value))
  const wordCountLabel = computed(() => {
    if (wordCount.value === null)
      return unavailable.value ? 'Word count unavailable' : 'Counting words…'
    return wordCount.value.toLocaleString() + (wordCount.value === 1 ? ' word' : ' words')
  })
  return { wordCount, wordCountLabel }
}
