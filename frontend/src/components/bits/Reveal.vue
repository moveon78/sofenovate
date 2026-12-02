<template>
  <div
    ref="rootRef"
    class="reveal"
    :class="[
      `reveal-${effect}`,
      { 'is-visible': visible, 'is-instant': instant }
    ]"
    :style="styleVars"
  >
    <slot />
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'

const props = defineProps({
  /** fade | up | blur | scale | left */
  effect: { type: String, default: 'up' },
  delay: { type: Number, default: 0 },
  duration: { type: Number, default: 680 },
  once: { type: Boolean, default: true },
  threshold: { type: Number, default: 0.12 },
  /** skip observer — show immediately (for above-the-fold) */
  instant: { type: Boolean, default: false }
})

const rootRef = ref(null)
const visible = ref(false)
let observer = null

const styleVars = computed(() => ({
  '--reveal-delay': `${props.delay}ms`,
  '--reveal-duration': `${props.duration}ms`
}))

onMounted(() => {
  if (props.instant || window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    visible.value = true
    return
  }
  observer = new IntersectionObserver(
    (entries) => {
      for (const entry of entries) {
        if (entry.isIntersecting) {
          visible.value = true
          if (props.once) observer?.unobserve(entry.target)
        } else if (!props.once) {
          visible.value = false
        }
      }
    },
    { threshold: props.threshold, rootMargin: '0px 0px -6% 0px' }
  )
  if (rootRef.value) observer.observe(rootRef.value)
})

onBeforeUnmount(() => observer?.disconnect())
</script>

<style scoped>
.reveal {
  --reveal-y: 20px;
  --reveal-x: 0px;
  --reveal-blur: 0px;
  --reveal-scale: 0.985;
  opacity: 0;
  transform: translate3d(var(--reveal-x), var(--reveal-y), 0) scale(var(--reveal-scale));
  filter: blur(var(--reveal-blur));
  transition:
    opacity var(--reveal-duration) cubic-bezier(0.16, 1, 0.3, 1),
    transform var(--reveal-duration) cubic-bezier(0.22, 1.2, 0.36, 1),
    filter calc(var(--reveal-duration) * 0.9) cubic-bezier(0.16, 1, 0.3, 1);
  transition-delay: var(--reveal-delay);
  will-change: transform, opacity, filter;
}

.reveal-up {
  --reveal-y: 20px;
}

.reveal-fade {
  --reveal-y: 0px;
}

.reveal-blur {
  --reveal-y: 10px;
  --reveal-blur: 8px;
}

.reveal-scale {
  --reveal-y: 8px;
  --reveal-scale: 0.96;
}

.reveal-left {
  --reveal-y: 0px;
  --reveal-x: -16px;
}

.reveal.is-visible,
.reveal.is-instant {
  opacity: 1;
  transform: translate3d(0, 0, 0) scale(1);
  filter: blur(0);
}

@media (prefers-reduced-motion: reduce) {
  .reveal {
    opacity: 1;
    transform: none;
    filter: none;
    transition: none;
  }
}
</style>
