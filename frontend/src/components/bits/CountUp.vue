<template>
  <span class="count-up" ref="rootRef">{{ display }}</span>
</template>

<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'

const props = defineProps({
  value: { type: [Number, String], default: 0 },
  duration: { type: Number, default: 900 },
  decimals: { type: Number, default: 0 },
  suffix: { type: String, default: '' },
  prefix: { type: String, default: '' }
})

const rootRef = ref(null)
const display = ref(format(0))
let raf = 0
let observer = null
let started = false

function toNumber(v) {
  const n = Number(v)
  return Number.isFinite(n) ? n : 0
}

function format(n) {
  const fixed = props.decimals > 0 ? n.toFixed(props.decimals) : String(Math.round(n))
  return `${props.prefix}${fixed}${props.suffix}`
}

function animateTo(target) {
  cancelAnimationFrame(raf)
  const from = toNumber(display.value.replace(/[^\d.-]/g, '')) || 0
  const start = performance.now()
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  if (reduced) {
    display.value = format(target)
    return
  }

  const tick = (now) => {
    const t = Math.min(1, (now - start) / props.duration)
    const eased = 1 - Math.pow(1 - t, 3)
    display.value = format(from + (target - from) * eased)
    if (t < 1) raf = requestAnimationFrame(tick)
  }
  raf = requestAnimationFrame(tick)
}

function startWhenVisible() {
  if (started) {
    animateTo(toNumber(props.value))
    return
  }
  const el = rootRef.value
  if (!el) return
  observer = new IntersectionObserver(
    (entries) => {
      if (entries.some((e) => e.isIntersecting)) {
        started = true
        animateTo(toNumber(props.value))
        observer?.disconnect()
      }
    },
    { threshold: 0.3 }
  )
  observer.observe(el)
}

onMounted(startWhenVisible)
onBeforeUnmount(() => {
  cancelAnimationFrame(raf)
  observer?.disconnect()
})

watch(
  () => props.value,
  (v) => {
    if (started) animateTo(toNumber(v))
  }
)
</script>

<style scoped>
.count-up {
  font-variant-numeric: tabular-nums;
}
</style>
