<template>
  <button
    type="button"
    class="option-card"
    :class="[toneClass, { selected }]"
    :aria-pressed="selected"
    @click="$emit('select')"
  >
    <span class="selection-badge" aria-hidden="true">
      <svg viewBox="0 0 20 20" role="presentation">
        <path d="M5.5 10.2 8.6 13.4 14.6 7.2" />
      </svg>
    </span>

    <div class="option-art">
      <OnboardingIllustration :kind="illustration" />
    </div>

    <div class="option-copy">
      <strong>{{ label }}</strong>
      <p>{{ description }}</p>
    </div>
  </button>
</template>

<script setup>
import { computed } from 'vue'
import OnboardingIllustration from './OnboardingIllustration.vue'

const props = defineProps({
  label: { type: String, required: true },
  description: { type: String, required: true },
  illustration: { type: String, default: 'score' },
  tone: { type: String, default: 'sage' },
  selected: { type: Boolean, default: false }
})

defineEmits(['select'])

const toneClass = computed(() => `tone-${props.tone}`)
</script>

<style scoped>
.option-card {
  position: relative;
  display: grid;
  grid-template-columns: 56px minmax(0, 1fr);
  gap: 14px;
  align-items: start;
  min-height: 0;
  padding: 16px;
  text-align: left;
  background: var(--surface-base);
  border: 1.5px solid var(--line-default);
  border-radius: 16px;
  box-shadow: var(--shadow-xs);
  cursor: pointer;
  transition:
    border-color 140ms var(--ease-standard),
    box-shadow 140ms var(--ease-standard),
    background 140ms var(--ease-standard),
    transform 140ms var(--ease-standard);
}

.option-card:hover {
  border-color: rgba(79, 70, 229, 0.35);
  box-shadow: var(--shadow-sm);
  transform: translateY(-1px);
}

.option-card:focus-visible {
  outline: none;
  box-shadow: 0 0 0 3px rgba(79, 70, 229, 0.18);
}

.option-card.selected {
  background: linear-gradient(180deg, rgba(238, 242, 255, 0.9), #fff);
  border-color: var(--brand-600);
  box-shadow: 0 0 0 3px rgba(79, 70, 229, 0.12), var(--shadow-sm);
}

.selection-badge {
  position: absolute;
  top: 12px;
  right: 12px;
  display: grid;
  width: 22px;
  height: 22px;
  place-items: center;
  color: white;
  background: var(--brand-600);
  border-radius: 999px;
  opacity: 0;
  transform: scale(0.85);
  transition: opacity 140ms ease, transform 140ms ease;
}

.option-card.selected .selection-badge {
  opacity: 1;
  transform: scale(1);
}

.selection-badge svg {
  width: 12px;
  height: 12px;
  fill: none;
  stroke: currentColor;
  stroke-width: 2.6;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.option-art {
  display: grid;
  width: 56px;
  height: 56px;
  place-items: center;
  border-radius: 14px;
  flex-shrink: 0;
}

.tone-sage .option-art { background: rgba(16, 185, 129, 0.12); color: #059669; }
.tone-mist .option-art { background: rgba(6, 182, 212, 0.12); color: #0891b2; }
.tone-gold .option-art { background: rgba(245, 158, 11, 0.14); color: #d97706; }
.tone-soft .option-art { background: var(--brand-soft); color: var(--brand-600); }

.option-copy {
  display: grid;
  gap: 4px;
  padding-right: 18px;
}

.option-copy strong {
  font-size: 0.98rem;
  line-height: 1.3;
  color: var(--ink-strong);
  letter-spacing: -0.02em;
}

.option-copy p {
  margin: 0;
  color: var(--ink-soft);
  line-height: 1.45;
  font-size: 0.8rem;
}
</style>
