<template>
  <div class="step-progress">
    <button
      type="button"
      class="back-button"
      :disabled="disableBack"
      aria-label="返回上一步"
      @click="$emit('back')"
    >
      <svg viewBox="0 0 20 20" role="presentation" aria-hidden="true">
        <path d="m11.8 4.8-5.2 5.2 5.2 5.2" />
      </svg>
    </button>

    <div class="progress-copy">
      <span>步骤 {{ currentLabel }} / {{ total }}</span>
      <div class="progress-track" aria-hidden="true">
        <span
          v-for="index in total"
          :key="index"
          class="progress-dot"
          :class="{ active: index <= currentLabel }"
        ></span>
      </div>
    </div>
  </div>
</template>

<script setup>
defineProps({
  currentLabel: {
    type: Number,
    required: true
  },
  total: {
    type: Number,
    required: true
  },
  disableBack: {
    type: Boolean,
    default: false
  }
})

defineEmits(['back'])
</script>

<style scoped>
.step-progress {
  display: flex;
  align-items: center;
  gap: 12px;
  width: min(860px, 100%);
  margin: 0 auto;
}

.back-button {
  display: grid;
  width: 40px;
  height: 40px;
  flex: 0 0 auto;
  place-items: center;
  color: var(--ink-strong);
  background: var(--surface-base);
  border: 1px solid var(--line-default);
  border-radius: var(--radius-sm);
  box-shadow: var(--shadow-xs);
  cursor: pointer;
  transition:
    border-color 140ms var(--ease-standard),
    background 140ms var(--ease-standard);
}

.back-button:hover:not(:disabled) {
  border-color: rgba(79, 70, 229, 0.35);
  background: var(--brand-tint);
}

.back-button:focus-visible {
  outline: none;
  box-shadow: 0 0 0 3px rgba(79, 70, 229, 0.18);
}

.back-button:disabled {
  opacity: 0.4;
  cursor: default;
}

.back-button svg {
  width: 16px;
  height: 16px;
  fill: none;
  stroke: currentColor;
  stroke-width: 2.1;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.progress-copy {
  display: grid;
  gap: 8px;
  min-width: 0;
  flex: 1;
}

.progress-copy span {
  color: var(--ink-soft);
  font-size: 0.78rem;
  font-weight: 650;
  letter-spacing: 0.04em;
}

.progress-track {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}

.progress-dot {
  height: 6px;
  border-radius: 999px;
  background: var(--line-default);
  transition: background 140ms ease;
}

.progress-dot.active {
  background: var(--brand-600);
}
</style>
