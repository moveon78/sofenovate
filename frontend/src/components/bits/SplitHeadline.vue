<template>
  <component
    :is="tag"
    ref="rootRef"
    class="split-headline"
    :class="{ ready, 'is-cjk': isCjk }"
    :style="rootVars"
  >
    <template v-if="isCjk">
      <!-- CJK / no spaces: one unit per character so the line can wrap -->
      <span
        v-for="(ch, i) in chars"
        :key="`${i}-${ch}`"
        class="split-char"
        :style="{ '--gi': i }"
      >{{ ch }}</span>
    </template>
    <template v-else>
      <span
        v-for="(word, wi) in words"
        :key="`${word}-${wi}`"
        class="split-word"
      >
        <span
          v-for="(ch, ci) in [...word]"
          :key="`${wi}-${ci}-${ch}`"
          class="split-char"
          :style="{ '--gi': globalIndex(wi, ci) }"
        >{{ ch }}</span>
        <span v-if="wi < words.length - 1" class="split-space">&nbsp;</span>
      </span>
    </template>
  </component>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'

const props = defineProps({
  text: { type: String, required: true },
  tag: { type: String, default: 'h1' },
  delay: { type: Number, default: 40 },
  duration: { type: Number, default: 620 },
  stagger: { type: Number, default: 22 }
})

const rootRef = ref(null)
const ready = ref(false)

/** No whitespace separators → treat as CJK / continuous script */
const isCjk = computed(() => !/\s/.test(props.text))
const chars = computed(() => [...props.text])
const words = computed(() => props.text.split(/\s+/).filter(Boolean))

const rootVars = computed(() => ({
  '--split-delay': `${props.delay}ms`,
  '--split-duration': `${props.duration}ms`,
  '--split-stagger': `${props.stagger}ms`
}))

function globalIndex(wi, ci) {
  let n = 0
  for (let i = 0; i < wi; i++) n += words.value[i].length
  return n + ci
}

onMounted(() => {
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  if (reduced) {
    ready.value = true
    return
  }
  requestAnimationFrame(() => {
    ready.value = true
  })
})
</script>

<style scoped>
.split-headline {
  display: block;
  margin: 0;
  max-width: 100%;
  perspective: 600px;
  overflow-wrap: anywhere;
  word-break: break-word;
}

.split-headline.is-cjk {
  /* Allow natural CJK line breaks between animated characters */
  white-space: normal;
}

.split-word {
  display: inline-block;
  white-space: nowrap;
}

.split-char {
  display: inline-block;
  opacity: 0;
  transform: translate3d(0, 0.55em, 0) rotateX(35deg);
  filter: blur(6px);
  will-change: transform, opacity, filter;
}

.split-headline.ready .split-char {
  animation: split-in var(--split-duration) cubic-bezier(0.22, 1, 0.36, 1) forwards;
  animation-delay: calc(var(--split-delay) + var(--gi) * var(--split-stagger));
}

.split-space {
  display: inline-block;
  width: 0.32em;
}

@keyframes split-in {
  to {
    opacity: 1;
    transform: translate3d(0, 0, 0) rotateX(0deg);
    filter: blur(0);
  }
}

@media (prefers-reduced-motion: reduce) {
  .split-char {
    opacity: 1;
    transform: none;
    filter: none;
    animation: none !important;
  }
}
</style>
