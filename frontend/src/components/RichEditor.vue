<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'
import { EditorContent, useEditor } from '@tiptap/vue-3'
import { Mark } from '@tiptap/core'
import { DOMParser as SchemaParser, type Slice } from '@tiptap/pm/model'
import { closeHistory } from '@tiptap/pm/history'
import { TextSelection, type Transaction } from '@tiptap/pm/state'
import type { EditorView } from '@tiptap/pm/view'
import { json, request } from '../api'
import StarterKit from '@tiptap/starter-kit'
import Placeholder from '@tiptap/extension-placeholder'
import { TableKit } from '@tiptap/extension-table'
import DOMPurify from 'dompurify'
import {
  Bold,
  Italic,
  List,
  ListOrdered,
  Heading1,
  Heading2,
  Code,
  Link2,
  Undo2,
  Redo2,
  Quote,
  RemoveFormatting,
} from '@lucide/vue'
const props = defineProps<{ modelValue: string; disabled?: boolean }>()
const emit = defineEmits<{
  'update:modelValue': [value: string]
  'text-change': [value: string]
  normalized: [value: string]
}>()
let pasteQueue = Promise.resolve()
let documentGeneration = 0
const pendingPositions = new Set<(tr: Transaction) => void>()
defineExpose({ finishPaste: () => pasteQueue })

function pasteMarkdown(view: EditorView, event: ClipboardEvent, fallback: Slice): boolean {
  const clipboard = event.clipboardData
  const text = clipboard?.getData('text/plain') || ''
  const { selection, storedMarks } = view.state
  if (
    !clipboard ||
    !/[#*_~`<>\[\]\\|]|(?:^|\n)\s*(?:[-+]\s|\d+[.)]\s|=+\s*$)/m.test(text) ||
    selection.$from.parent.type.spec.code ||
    (storedMarks || selection.$from.marks()).some((mark) => mark.type.name === 'code')
  )
    return false

  const html = clipboard.getData('text/html')
  const normalized = request<{ html: string }>('/api/paste', {
    ...json('POST', html ? { html } : { text }),
    signal: AbortSignal.timeout(4000),
  }).catch(() => null)
  const generation = documentGeneration
  let { from, to } = selection
  const selected = view.state.doc.slice(from, to)
  const followEdits = (tr: Transaction) => {
    // Earlier pastes at the same cursor go first. Typing meanwhile goes after this paste.
    const side = tr.getMeta('normalizedPaste') ? 1 : -1
    from = tr.mapping.map(from, side)
    to = Math.max(from, tr.mapping.map(to, side))
  }
  pendingPositions.add(followEdits)
  pasteQueue = pasteQueue.then(async () => {
    try {
      const answer = await normalized
      if (view.isDestroyed || generation !== documentGeneration) return
      let slice = fallback
      if (answer?.html) {
        const container = document.createElement('div')
        container.innerHTML = DOMPurify.sanitize(answer.html)
        slice = SchemaParser.fromSchema(view.state.schema).parseSlice(container)
      }
      const state = view.state
      // A pending paste must never overwrite text typed into the former selection.
      if (!selected.eq(state.doc.slice(from, to))) to = from
      const moved = state.selection.from !== from || state.selection.to !== to
      const tr = state.tr.setSelection(
        TextSelection.between(state.doc.resolve(from), state.doc.resolve(to)),
      )
      tr.replaceSelection(slice)
      if (moved) tr.setSelection(state.selection.map(tr.doc, tr.mapping))
      view.dispatch(closeHistory(tr).setMeta('normalizedPaste', true).setMeta('uiEvent', 'paste'))
    } finally {
      pendingPositions.delete(followEdits)
    }
  })
  return true
}

const editor = useEditor({
  // The service parses the whole paste, so Markdown inside a code fence stays literal.
  enablePasteRules: false,
  extensions: [
    Mark.create({
      name: 'literal',
      inclusive: false,
      parseHTML: () => [{ tag: 'span[data-literal="true"]' }],
      renderHTML: () => ['span', { 'data-literal': 'true' }, 0],
    }),
    StarterKit.configure({
      link: {
        openOnClick: false,
        HTMLAttributes: { rel: 'noopener noreferrer', target: '_blank' },
      },
    }),
    Placeholder.configure({
      placeholder: 'Paste or type your text here…',
    }),
    TableKit,
  ],
  content: DOMPurify.sanitize(props.modelValue),
  editorProps: {
    attributes: {
      'aria-label': 'Document text',
      role: 'textbox',
      'aria-multiline': 'true',
      spellcheck: 'true',
    },
    transformPastedHTML: (html) => DOMPurify.sanitize(html),
    handlePaste: pasteMarkdown,
  },
  onTransaction: ({ transaction }) => pendingPositions.forEach((follow) => follow(transaction)),
  onCreate: ({ editor }) => {
    editor.setEditable(!props.disabled, false)
    emit('normalized', editor.getHTML())
    emit('text-change', editor.getText({ blockSeparator: '\n' }))
  },
  onUpdate: ({ editor }) => {
    emit('update:modelValue', editor.getHTML())
    emit('text-change', editor.getText({ blockSeparator: '\n' }))
  },
})
watch(
  () => props.modelValue,
  (value) => {
    if (editor.value && value !== editor.value.getHTML()) {
      documentGeneration++
      editor.value.commands.setContent(DOMPurify.sanitize(value), { emitUpdate: false })
      emit('normalized', editor.value.getHTML())
      emit('text-change', editor.value.getText({ blockSeparator: '\n' }))
    }
  },
)
watch(
  () => props.disabled,
  (value) => editor.value?.setEditable(!value, false),
  { immediate: true },
)
const linkOpen = ref(false),
  linkUrl = ref(''),
  linkError = ref(''),
  linkInput = ref<HTMLInputElement | null>(null)
async function addLink() {
  if (!editor.value) return
  linkUrl.value = String(editor.value.getAttributes('link').href || '')
  linkError.value = ''
  linkOpen.value = true
  await nextTick()
  linkInput.value?.focus()
}
function applyLink() {
  if (!editor.value) return
  if (!linkUrl.value.trim()) {
    editor.value.chain().focus().extendMarkRange('link').unsetLink().run()
    linkOpen.value = false
    return
  }
  try {
    const url = new URL(linkUrl.value)
    if (!['https:', 'http:', 'mailto:'].includes(url.protocol)) throw Error()
    editor.value.chain().focus().extendMarkRange('link').setLink({ href: url.href }).run()
    linkOpen.value = false
  } catch {
    linkError.value = 'Use an https, http, or mailto link.'
  }
}
</script>
<template>
  <div class="rich-editor" :class="{ disabled }" :inert="disabled">
    <details v-if="editor" class="formatting-toggle">
      <summary>Formatting</summary>
      <div class="editor-toolbar" role="toolbar" aria-label="Text formatting">
        <button
          type="button"
          aria-label="Bold"
          title="Bold (⌘B)"
          :aria-pressed="editor.isActive('bold')"
          @click="editor.chain().focus().toggleBold().run()"
        >
          <Bold :size="16" />
        </button>
        <button
          type="button"
          aria-label="Italic"
          title="Italic (⌘I)"
          :aria-pressed="editor.isActive('italic')"
          @click="editor.chain().focus().toggleItalic().run()"
        >
          <Italic :size="16" />
        </button>
        <span class="tool-divider" />
        <button
          type="button"
          aria-label="Heading 1"
          title="Heading 1"
          :aria-pressed="editor.isActive('heading', { level: 1 })"
          @click="editor.chain().focus().toggleHeading({ level: 1 }).run()"
        >
          <Heading1 :size="17" />
        </button>
        <button
          type="button"
          aria-label="Heading 2"
          title="Heading 2"
          :aria-pressed="editor.isActive('heading', { level: 2 })"
          @click="editor.chain().focus().toggleHeading({ level: 2 }).run()"
        >
          <Heading2 :size="17" />
        </button>
        <button
          type="button"
          aria-label="Bullet list"
          title="Bullet list"
          :aria-pressed="editor.isActive('bulletList')"
          @click="editor.chain().focus().toggleBulletList().run()"
        >
          <List :size="17" />
        </button>
        <button
          type="button"
          aria-label="Numbered list"
          title="Numbered list"
          :aria-pressed="editor.isActive('orderedList')"
          @click="editor.chain().focus().toggleOrderedList().run()"
        >
          <ListOrdered :size="17" />
        </button>
        <button
          type="button"
          aria-label="Block quote"
          title="Block quote"
          :aria-pressed="editor.isActive('blockquote')"
          @click="editor.chain().focus().toggleBlockquote().run()"
        >
          <Quote :size="16" />
        </button>
        <span class="tool-divider" />
        <button
          type="button"
          aria-label="Add link"
          title="Add link"
          :aria-pressed="editor.isActive('link')"
          @click="addLink"
        >
          <Link2 :size="16" />
        </button>
        <button
          type="button"
          aria-label="Code block"
          title="Code block"
          :aria-pressed="editor.isActive('codeBlock')"
          @click="editor.chain().focus().toggleCodeBlock().run()"
        >
          <Code :size="17" />
        </button>
        <button
          type="button"
          aria-label="Clear formatting"
          title="Clear formatting"
          @click="editor.chain().focus().unsetAllMarks().clearNodes().run()"
        >
          <RemoveFormatting :size="17" />
        </button>
        <span class="tool-spacer" />
        <button
          type="button"
          aria-label="Undo"
          title="Undo"
          :disabled="!editor.can().undo()"
          @click="editor.chain().focus().undo().run()"
        >
          <Undo2 :size="16" />
        </button>
        <button
          type="button"
          aria-label="Redo"
          title="Redo"
          :disabled="!editor.can().redo()"
          @click="editor.chain().focus().redo().run()"
        >
          <Redo2 :size="16" />
        </button>
      </div>
    </details>
    <form v-if="linkOpen" class="link-form" @submit.prevent="applyLink">
      <label
        >Link URL<input
          ref="linkInput"
          v-model="linkUrl"
          placeholder="https://…"
          aria-label="Link URL"
          @keydown.esc.prevent="linkOpen = false" /></label
      ><button type="submit" class="button subtle">Apply</button
      ><button type="button" class="text-button" @click="linkOpen = false">Cancel</button>
      <p v-if="linkError" role="alert">{{ linkError }}</p>
    </form>
    <EditorContent :editor="editor" />
  </div>
</template>
