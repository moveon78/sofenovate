<template>
  <div class="metric-strip">
    <article v-for="item in items" :key="item.label" class="metric-item">
      <span>{{ item.label }}</span>
      <strong>
        <CountUp :value="item.value" />
        <small v-if="item.unit">{{ item.unit }}</small>
      </strong>
    </article>
  </div>
</template>

<script setup>
import { CountUp } from '../bits'

defineProps({
  items: {
    type: Array,
    default: () => []
  }
})
</script>

<style scoped>
.metric-item {
  position: relative;
  overflow: hidden;
  transition: transform var(--motion-base) var(--ease-premium);
}

.metric-item::before {
  content: '';
  position: absolute;
  left: 0;
  top: 18%;
  bottom: 18%;
  width: 2px;
  border-radius: 999px;
  background: linear-gradient(180deg, var(--brand-500), transparent);
  opacity: 0.65;
}

.metric-item:hover {
  transform: translateY(-1px);
}

.metric-item strong {
  font-variant-numeric: tabular-nums;
}
</style>
