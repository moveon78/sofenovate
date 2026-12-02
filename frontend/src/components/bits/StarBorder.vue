<template>
  <component
    :is="tag"
    class="star-border"
    :class="[`tone-${tone}`, { block, lg }]"
    v-bind="$attrs"
  >
    <span class="star-border-inner">
      <slot />
    </span>
  </component>
</template>

<script setup>
defineProps({
  tag: { type: String, default: 'button' },
  tone: { type: String, default: 'brand' },
  block: { type: Boolean, default: false },
  lg: { type: Boolean, default: false }
})
</script>

<style scoped>
/* Solid primary CTA — no marquee / spinning border */
.star-border {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 0;
  border: 0;
  background: transparent;
  border-radius: 12px;
  cursor: pointer;
}

.star-border.block {
  width: 100%;
}

.star-border-inner {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  min-height: 42px;
  padding: 0 18px;
  width: 100%;
  border-radius: 12px;
  background: linear-gradient(145deg, var(--brand-500), var(--brand-700));
  color: #fff;
  font-weight: 650;
  font-size: 0.9rem;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.18),
    0 6px 16px rgba(var(--brand-rgb), 0.18);
  transition:
    transform 160ms var(--ease-premium),
    filter 160ms ease,
    box-shadow 160ms ease;
}

.tone-accent .star-border-inner {
  background: linear-gradient(145deg, var(--accent-500), var(--accent-600));
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.18),
    0 6px 16px rgba(var(--accent-rgb), 0.16);
}

.star-border.lg .star-border-inner {
  min-height: 48px;
  padding: 0 22px;
  font-size: 0.95rem;
}

.star-border:hover .star-border-inner {
  transform: translateY(-1px);
  filter: brightness(1.03);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.2),
    0 8px 18px rgba(var(--brand-rgb), 0.22);
}

.tone-accent:hover .star-border-inner {
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.2),
    0 8px 18px rgba(var(--accent-rgb), 0.2);
}

.star-border:active .star-border-inner {
  transform: translateY(0);
  filter: brightness(0.98);
}

.star-border:disabled .star-border-inner,
.star-border[disabled] .star-border-inner {
  opacity: 0.55;
  cursor: not-allowed;
  transform: none;
  filter: none;
}

@media (prefers-reduced-motion: reduce) {
  .star-border-inner {
    transition: none;
  }
  .star-border:hover .star-border-inner {
    transform: none;
  }
}
</style>
