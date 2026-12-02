<template>
  <div class="mascot-guide" :class="[`mascot-${mood}`, compact ? 'compact' : '']">
    <div class="mascot-shell">
      <GuideSpirit :variant="compact ? 'rail' : 'hero'" :mood="mood" />
    </div>
    <div v-if="badge" class="mascot-badge">{{ badge }}</div>
  </div>
</template>

<script setup>
import GuideSpirit from '../GuideSpirit.vue'

defineProps({
  mood: {
    type: String,
    default: 'guide'
  },
  badge: {
    type: String,
    default: ''
  },
  compact: {
    type: Boolean,
    default: false
  }
})
</script>

<style scoped>
.mascot-guide {
  position: relative;
  display: grid;
  place-items: center;
  gap: 12px;
}

.mascot-shell {
  position: relative;
  display: grid;
  place-items: center;
}

.mascot-badge {
  display: inline-flex;
  align-items: center;
  min-height: 34px;
  padding: 0 14px;
  color: #52776b;
  background: var(--surface-base);
  border: 1px solid rgba(82, 119, 107, 0.16);
  border-radius: 999px;
  box-shadow: 0 10px 24px rgba(16, 36, 64, 0.06);
  font-size: 0.9rem;
  font-weight: 600;
}

.compact .mascot-badge {
  font-size: 0.84rem;
}
</style>
