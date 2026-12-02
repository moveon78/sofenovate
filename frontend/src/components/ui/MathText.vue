<template>
  <component
    :is="tag"
    class="math-text"
    :class="{ 'math-text--block': block }"
    v-html="DOMPurify.sanitize(html)"
  />
</template>

<script setup>
import DOMPurify from 'dompurify'
import { computed } from 'vue'
import 'katex/dist/katex.min.css'
import { renderMathText } from '../../utils/mathText.mjs'

const props = defineProps({
  text: { type: [String, Number], default: '' },
  tag: { type: String, default: 'span' },
  block: { type: Boolean, default: false }
})

const html = computed(() => renderMathText(props.text))
</script>

<style scoped>
.math-text {
  white-space: normal;
}

.math-text--block {
  display: block;
}

.math-text :deep(.katex) {
  font-size: 1.04em;
}

.math-text :deep(.katex-display) {
  margin: 0.75em 0;
  overflow-x: auto;
  overflow-y: hidden;
  text-align: left;
}
</style>

