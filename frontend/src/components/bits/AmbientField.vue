<template>
  <div
    class="ambient-field"
    :class="[`variant-${variant}`, { intense }]"
    aria-hidden="true"
  >
    <canvas ref="canvasRef" class="ambient-canvas" />
    <div class="ambient-veil" />
    <div class="ambient-grid" />
  </div>
</template>

<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'

const props = defineProps({
  /** soft | hero | auth */
  variant: { type: String, default: 'soft' },
  intense: { type: Boolean, default: false },
  particleCount: { type: Number, default: 0 }
})

const canvasRef = ref(null)
let raf = 0
let ctx = null
let particles = []
let w = 0
let h = 0
let dpr = 1
let reduced = false
let running = false

function prefersReducedMotion() {
  return typeof window !== 'undefined'
    && window.matchMedia('(prefers-reduced-motion: reduce)').matches
}

function countForVariant() {
  if (props.particleCount > 0) return props.particleCount
  if (props.variant === 'hero') return props.intense ? 56 : 40
  if (props.variant === 'auth') return 32
  return 22
}

function brandRgb() {
  const raw = getComputedStyle(document.documentElement)
    .getPropertyValue('--brand-rgb')
    .trim() || '55, 100, 96'
  return raw
}

function accentRgb() {
  const raw = getComputedStyle(document.documentElement)
    .getPropertyValue('--accent-rgb')
    .trim() || '156, 124, 88'
  return raw
}

function spawn() {
  const n = countForVariant()
  const br = brandRgb()
  const ar = accentRgb()
  particles = Array.from({ length: n }, (_, i) => {
    const useAccent = i % 3 === 0
    return {
      x: Math.random() * w,
      y: Math.random() * h,
      r: 0.6 + Math.random() * (props.intense ? 2.4 : 1.6),
      vx: (Math.random() - 0.5) * (props.intense ? 0.28 : 0.16),
      vy: (Math.random() - 0.5) * (props.intense ? 0.28 : 0.16),
      a: 0.12 + Math.random() * 0.28,
      rgb: useAccent ? ar : br,
      pulse: Math.random() * Math.PI * 2,
      speed: 0.008 + Math.random() * 0.012
    }
  })
}

function resize() {
  const el = canvasRef.value
  if (!el) return
  const parent = el.parentElement
  const rect = parent.getBoundingClientRect()
  dpr = Math.min(window.devicePixelRatio || 1, 2)
  w = Math.max(1, Math.floor(rect.width))
  h = Math.max(1, Math.floor(rect.height))
  el.width = Math.floor(w * dpr)
  el.height = Math.floor(h * dpr)
  el.style.width = `${w}px`
  el.style.height = `${h}px`
  ctx = el.getContext('2d')
  if (ctx) ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
  spawn()
}

function tick() {
  if (!running || !ctx) return
  ctx.clearRect(0, 0, w, h)

  // Soft orbs
  for (const p of particles) {
    p.pulse += p.speed
    p.x += p.vx
    p.y += p.vy
    if (p.x < -20) p.x = w + 20
    if (p.x > w + 20) p.x = -20
    if (p.y < -20) p.y = h + 20
    if (p.y > h + 20) p.y = -20

    const glow = p.r * (2.2 + Math.sin(p.pulse) * 0.6)
    const alpha = p.a * (0.75 + Math.sin(p.pulse * 1.3) * 0.25)
    const g = ctx.createRadialGradient(p.x, p.y, 0, p.x, p.y, glow * 6)
    g.addColorStop(0, `rgba(${p.rgb}, ${alpha})`)
    g.addColorStop(0.45, `rgba(${p.rgb}, ${alpha * 0.25})`)
    g.addColorStop(1, `rgba(${p.rgb}, 0)`)
    ctx.fillStyle = g
    ctx.beginPath()
    ctx.arc(p.x, p.y, glow * 6, 0, Math.PI * 2)
    ctx.fill()
  }

  // Subtle linking lines (tech mesh)
  ctx.lineWidth = 0.6
  for (let i = 0; i < particles.length; i++) {
    for (let j = i + 1; j < particles.length; j++) {
      const a = particles[i]
      const b = particles[j]
      const dx = a.x - b.x
      const dy = a.y - b.y
      const dist = Math.hypot(dx, dy)
      const max = props.intense ? 120 : 90
      if (dist < max) {
        const t = 1 - dist / max
        ctx.strokeStyle = `rgba(${a.rgb}, ${t * 0.12})`
        ctx.beginPath()
        ctx.moveTo(a.x, a.y)
        ctx.lineTo(b.x, b.y)
        ctx.stroke()
      }
    }
  }

  raf = requestAnimationFrame(tick)
}

function start() {
  stop()
  reduced = prefersReducedMotion()
  resize()
  if (reduced) {
    // Static frame only
    if (ctx) {
      tick()
      cancelAnimationFrame(raf)
    }
    return
  }
  running = true
  raf = requestAnimationFrame(tick)
}

function stop() {
  running = false
  if (raf) cancelAnimationFrame(raf)
  raf = 0
}

let ro = null
onMounted(() => {
  start()
  ro = typeof ResizeObserver !== 'undefined'
    ? new ResizeObserver(() => {
        resize()
      })
    : null
  if (ro && canvasRef.value?.parentElement) ro.observe(canvasRef.value.parentElement)
  window.addEventListener('resize', resize)
})

onBeforeUnmount(() => {
  stop()
  ro?.disconnect()
  window.removeEventListener('resize', resize)
})

watch(() => [props.variant, props.intense, props.particleCount], () => {
  start()
})
</script>

<style scoped>
.ambient-field {
  position: absolute;
  inset: 0;
  overflow: hidden;
  pointer-events: none;
  z-index: 0;
}

.ambient-canvas {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  display: block;
}

.ambient-veil {
  position: absolute;
  inset: 0;
  background:
    radial-gradient(ellipse 80% 55% at 50% 0%, rgba(var(--brand-rgb), 0.1), transparent 60%),
    radial-gradient(ellipse 50% 40% at 90% 20%, rgba(var(--accent-rgb), 0.08), transparent 55%),
    radial-gradient(ellipse 45% 35% at 10% 80%, rgba(var(--brand-rgb), 0.06), transparent 50%);
  opacity: 0.9;
}

.ambient-grid {
  position: absolute;
  inset: -20%;
  background-image:
    linear-gradient(rgba(var(--brand-rgb), 0.035) 1px, transparent 1px),
    linear-gradient(90deg, rgba(var(--brand-rgb), 0.035) 1px, transparent 1px);
  background-size: 48px 48px;
  mask-image: radial-gradient(ellipse 70% 60% at 50% 40%, #000 20%, transparent 75%);
  opacity: 0.55;
  animation: ambient-grid-drift 48s linear infinite;
}

.variant-hero .ambient-veil {
  opacity: 1;
}

.variant-hero .ambient-grid {
  opacity: 0.7;
}

.variant-soft .ambient-grid {
  opacity: 0.35;
}

.intense .ambient-veil {
  background:
    radial-gradient(ellipse 70% 50% at 30% 10%, rgba(var(--brand-rgb), 0.16), transparent 55%),
    radial-gradient(ellipse 55% 45% at 85% 15%, rgba(var(--accent-rgb), 0.12), transparent 50%),
    radial-gradient(ellipse 50% 40% at 60% 90%, rgba(var(--brand-rgb), 0.1), transparent 50%);
}

@keyframes ambient-grid-drift {
  from { transform: translate3d(0, 0, 0); }
  to { transform: translate3d(48px, 24px, 0); }
}

@media (prefers-reduced-motion: reduce) {
  .ambient-grid {
    animation: none;
  }
}
</style>
