<template>
  <component
    :is="tag"
    ref="rootRef"
    class="spotlight-card"
    :class="[`radius-${radius}`, { interactive, elevated }]"
    @pointermove="onMove"
    @pointerleave="onLeave"
    @pointerenter="onEnter"
  >
    <div class="spotlight-glow" :style="glowStyle" />
    <div class="spotlight-border" :style="borderStyle" />
    <div class="spotlight-body">
      <slot />
    </div>
  </component>
</template>

<script setup>
import { computed, ref } from 'vue'

defineProps({
  tag: { type: String, default: 'div' },
  radius: { type: String, default: 'lg' },
  interactive: { type: Boolean, default: true },
  elevated: { type: Boolean, default: false }
})

const rootRef = ref(null)
const x = ref(50)
const y = ref(40)
const active = ref(false)

const glowStyle = computed(() => ({
  /* Soft follow-light — low contrast so it doesn't steal focus from content */
  background: `radial-gradient(380px circle at ${x.value}% ${y.value}%, rgba(var(--brand-rgb), ${active.value ? 0.06 : 0.025}), transparent 62%)`
}))

const borderStyle = computed(() => ({
  background: `radial-gradient(280px circle at ${x.value}% ${y.value}%, rgba(var(--brand-rgb), ${active.value ? 0.2 : 0.08}), transparent 58%)`
}))

function onMove(e) {
  const el = rootRef.value
  if (!el) return
  const rect = el.getBoundingClientRect()
  x.value = ((e.clientX - rect.left) / rect.width) * 100
  y.value = ((e.clientY - rect.top) / rect.height) * 100
  active.value = true
}

function onEnter() {
  active.value = true
}

function onLeave() {
  active.value = false
  x.value = 50
  y.value = 40
}
</script>

<style scoped>
.spotlight-card {
  position: relative;
  isolation: isolate;
  overflow: hidden;
  border-radius: var(--radius-lg);
  background: var(--glass-inset, var(--surface-base));
  border: 0.5px solid var(--glass-stroke-soft, var(--line-default));
  box-shadow: var(--glass-highlight-soft), var(--glass-shadow-soft);
  transition:
    transform var(--motion-base) var(--ease-premium),
    box-shadow var(--motion-base) var(--ease-premium),
    border-color var(--motion-base) var(--ease-premium);
}

.spotlight-card.elevated {
  background: var(--glass-veil), var(--glass-fill);
  border-color: var(--glass-stroke);
  box-shadow: var(--glass-highlight), var(--glass-shadow-float);
  backdrop-filter: blur(16px) saturate(160%);
  -webkit-backdrop-filter: blur(16px) saturate(160%);
}

.spotlight-card.radius-md { border-radius: var(--radius-md); }
.spotlight-card.radius-lg { border-radius: var(--radius-lg); }
.spotlight-card.radius-xl { border-radius: var(--radius-xl); }
.spotlight-card.radius-20 { border-radius: 20px; }

.spotlight-glow {
  position: absolute;
  inset: 0;
  z-index: 0;
  pointer-events: none;
  transition: opacity 200ms ease;
}

.spotlight-border {
  position: absolute;
  inset: 0;
  z-index: 0;
  pointer-events: none;
  padding: 1px;
  border-radius: inherit;
  -webkit-mask:
    linear-gradient(#fff 0 0) content-box,
    linear-gradient(#fff 0 0);
  -webkit-mask-composite: xor;
  mask:
    linear-gradient(#fff 0 0) content-box,
    linear-gradient(#fff 0 0);
  mask-composite: exclude;
  opacity: 0.45;
}

.spotlight-body {
  position: relative;
  z-index: 1;
}

.spotlight-card.interactive:hover {
  transform: translateY(-1px);
  box-shadow: var(--glass-highlight-soft), var(--glass-shadow-soft);
}

@media (prefers-reduced-motion: reduce) {
  .spotlight-card.interactive:hover {
    transform: none;
  }
}
</style>
