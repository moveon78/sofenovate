<template>
  <div class="electric-border" :class="{ active }">
    <div class="electric-ring" aria-hidden="true" />
    <div class="electric-content">
      <slot />
    </div>
  </div>
</template>

<script setup>
defineProps({
  active: { type: Boolean, default: true }
})
</script>

<style scoped>
.electric-border {
  position: relative;
  border-radius: inherit;
}

/* Soft static rim only — no marquee / flowing border */
.electric-ring {
  position: absolute;
  inset: 0;
  border-radius: inherit;
  pointer-events: none;
  opacity: 0;
  transition: opacity 220ms ease;
  box-shadow:
    0 0 0 1px rgba(var(--brand-rgb), 0.1),
    0 0 18px rgba(var(--brand-rgb), 0.06);
}

.electric-border.active .electric-ring,
.electric-border:hover .electric-ring {
  opacity: 1;
}

.electric-content {
  position: relative;
  z-index: 1;
  border-radius: inherit;
}

</style>
