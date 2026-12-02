<template>
  <div class="section-header" :class="{ compact }">
    <div class="section-header-copy">
      <h2 v-if="title" class="section-header-title">{{ title }}</h2>
      <h3 v-else-if="subtitleAsTitle" class="section-header-title sm">{{ subtitleAsTitle }}</h3>
    </div>
    <div v-if="$slots.action" class="section-header-action">
      <slot name="action" />
    </div>
  </div>
</template>

<script setup>
defineProps({
  kicker: { type: String, default: '' },
  title: { type: String, default: '' },
  subtitleAsTitle: { type: String, default: '' },
  description: { type: String, default: '' },
  compact: { type: Boolean, default: false }
})
</script>

<style scoped>
.section-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
}

.section-header.compact {
  margin-bottom: 8px;
}

.section-header-copy {
  min-width: 0;
}

.section-header-title {
  margin: 2px 0 0;
  font-size: var(--text-title);
  line-height: 1.25;
  letter-spacing: -0.025em;
}

.section-header-title.sm {
  font-size: 1rem;
}

.section-header-copy p {
  margin: 4px 0 0;
  color: var(--ink-soft);
  font-size: 0.84rem;
  line-height: 1.5;
}

.section-header-action {
  flex-shrink: 0;
}

@media (max-width: 760px) {
  .section-header {
    flex-direction: column;
  }
}
</style>
