<script setup lang="ts">
import type { FrontierReview, Version } from '../types'
import { validScan } from '../domain'
defineProps<{ review: FrontierReview; before?: Version; after: Version }>()
</script>
<template>
  <section class="frontier-result" aria-label="Factual review">
    <h3>Factual review</h3>
    <p>
      {{ review.model }} ·
      {{
        review.verified &&
        review.status !== 'needs_attention' &&
        !review.quality_blockers?.length &&
        !review.issues?.length
          ? 'Checked against the original'
          : 'Needs attention'
      }}
    </p>
    <p v-if="before && before.id !== after.id">
      <strong>Before review:</strong>
      {{
        review.previous_label ||
        validScan(before, 'pangram-4', review.previous_scan_id)?.label ||
        'Unscanned'
      }}
      ·
      <strong>Corrected text:</strong>
      {{
        review.corrected_label ||
        validScan(after, 'pangram-4', review.corrected_scan_id)?.label ||
        'Unscanned'
      }}
    </p>
    <p v-else-if="before?.id === after.id">
      The text was unchanged. Its existing Pangram score still applies.
    </p>
    <div v-if="review.issues?.length || review.quality_blockers?.length" class="notice warning">
      <strong>Claims to check</strong>
      <ul>
        <li v-for="blocker in review.quality_blockers" :key="blocker">{{ blocker }}</li>
        <li v-for="(issue, i) in review.issues" :key="i">{{ issue.claim }} — {{ issue.reason }}</li>
      </ul>
    </div>
    <details v-if="review.edits?.length">
      <summary>
        {{ review.edits.length }} {{ review.edits.length === 1 ? 'correction' : 'corrections' }} and
        supporting evidence
      </summary>
      <ol>
        <li v-for="(edit, i) in review.edits" :key="i">
          <del>{{ edit.before }}</del> <ins>{{ edit.after }}</ins>
          <p>{{ edit.reason }}</p>
          <p v-if="edit.evidence">
            Original wording: <q>{{ edit.evidence }}</q>
          </p>
        </li>
      </ol>
    </details>
  </section>
</template>
<style scoped>
.frontier-result {
  margin: 15px 0;
  padding: 12px 15px;
  border-left: 2px solid #9ba6af;
  background: #f7f8f9;
  overflow-wrap: anywhere;
}
.frontier-result h3 {
  margin-top: 0;
}
.frontier-result li + li {
  margin-top: 0.6em;
}
.frontier-result del {
  background: #fbe9e7;
}
.frontier-result ins {
  background: #e1f1e4;
}
</style>
