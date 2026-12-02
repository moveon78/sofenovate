<template>
  <div class="theme-picker" :class="[`density-${density}`, { compact }]">
    <header v-if="showHeader" class="theme-picker-head">
      <div class="theme-picker-copy">
        <strong>{{ title }}</strong>
        <span v-if="subtitle">{{ subtitle }}</span>
      </div>
      <span v-if="currentTheme" class="theme-current-pill">
        {{ currentTheme.name }} · {{ currentTheme.tagline }}
      </span>
    </header>

    <div
      class="theme-grid"
      role="listbox"
      :aria-label="title"
      :aria-activedescendant="activeOptionId"
    >
      <button
        v-for="theme in themes"
        :id="optionId(theme.id)"
        :key="theme.id"
        type="button"
        role="option"
        class="theme-card"
        :class="{ selected: themeId === theme.id, dark: theme.mode === 'dark' }"
        :aria-selected="themeId === theme.id"
        :title="theme.description"
        @click="select(theme.id)"
      >
        <span class="theme-swatches" aria-hidden="true">
          <i
            v-for="(color, idx) in theme.swatches"
            :key="idx"
            class="swatch"
            :style="{ background: color }"
          />
        </span>
        <span class="theme-meta">
          <strong>{{ theme.name }}</strong>
          <em>{{ theme.tagline }}</em>
        </span>
        <span v-if="themeId === theme.id" class="theme-check" aria-hidden="true">
          <el-icon><Check /></el-icon>
        </span>
      </button>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { Check } from '@element-plus/icons-vue'
import { useTheme } from '../../composables/useTheme'

const props = defineProps({
  title: { type: String, default: '外观主题' },
  subtitle: { type: String, default: '选择一套全局配色，立即生效并自动记住' },
  showHeader: { type: Boolean, default: true },
  /** "comfortable" | "dense" */
  density: { type: String, default: 'comfortable' },
  /** Smaller cards for dropdowns */
  compact: { type: Boolean, default: false },
})

const emit = defineEmits(['change'])

const { themes, themeId, currentTheme, setTheme } = useTheme()

const activeOptionId = computed(() => optionId(themeId.value))

function optionId(id) {
  return `theme-option-${id}`
}

function select(id) {
  if (id === themeId.value) return
  setTheme(id)
  emit('change', id)
}
</script>

<style scoped>
.theme-picker {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.theme-picker-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.theme-picker-copy {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.theme-picker-copy strong {
  font-size: 0.92rem;
  font-weight: 600;
  color: var(--ink-strong);
  letter-spacing: -0.02em;
}

.theme-picker-copy span {
  font-size: 0.78rem;
  color: var(--ink-soft);
  line-height: 1.45;
}

.theme-current-pill {
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  padding: 4px 10px;
  border-radius: var(--radius-pill);
  background: var(--brand-soft);
  color: var(--brand-700);
  font-size: 0.72rem;
  font-weight: 600;
  border: 1px solid rgba(var(--brand-rgb), 0.12);
}

.theme-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(148px, 1fr));
  gap: 10px;
}

.theme-picker.compact .theme-grid {
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}

.theme-picker.density-dense .theme-grid {
  gap: 8px;
}

.theme-card {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: stretch;
  gap: 10px;
  padding: 12px;
  border-radius: var(--radius-md);
  border: 1px solid var(--line-default);
  background: var(--surface-base);
  box-shadow: var(--shadow-xs);
  text-align: left;
  transition:
    border-color var(--motion-fast) var(--ease-standard),
    box-shadow var(--motion-fast) var(--ease-standard),
    transform var(--motion-fast) var(--ease-premium),
    background var(--motion-fast) var(--ease-standard);
}

.theme-picker.compact .theme-card {
  padding: 10px;
  gap: 8px;
}

.theme-card:hover {
  border-color: var(--line-strong);
  box-shadow: var(--shadow-sm);
  transform: translateY(-1px);
}

.theme-card:focus-visible {
  outline: none;
  border-color: var(--brand-600);
  box-shadow: 0 0 0 3px rgba(var(--brand-rgb), 0.16);
}

.theme-card.selected {
  border-color: rgba(var(--brand-rgb), 0.45);
  background: linear-gradient(
    160deg,
    var(--brand-tint),
    var(--surface-base)
  );
  box-shadow:
    0 0 0 1px rgba(var(--brand-rgb), 0.12),
    var(--shadow-sm);
}

.theme-swatches {
  display: flex;
  height: 36px;
  border-radius: var(--radius-sm);
  overflow: hidden;
  border: 1px solid var(--line-soft);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.35);
}

.theme-picker.compact .theme-swatches {
  height: 28px;
}

.theme-card.dark .theme-swatches {
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.06);
}

.swatch {
  flex: 1 1 0;
  display: block;
  min-width: 0;
}

.theme-meta {
  display: flex;
  flex-direction: column;
  gap: 1px;
  min-width: 0;
  padding-right: 18px;
}

.theme-meta strong {
  font-size: 0.84rem;
  font-weight: 600;
  color: var(--ink-strong);
  letter-spacing: -0.015em;
}

.theme-meta em {
  font-style: normal;
  font-size: 0.72rem;
  color: var(--ink-soft);
}

.theme-check {
  position: absolute;
  top: 10px;
  right: 10px;
  display: grid;
  place-items: center;
  width: 20px;
  height: 20px;
  border-radius: 999px;
  background: var(--brand-600);
  color: var(--brand-on, #fff);
  font-size: 12px;
  box-shadow: 0 2px 6px rgba(var(--brand-rgb), 0.28);
}

.theme-picker.compact .theme-check {
  top: 8px;
  right: 8px;
  width: 18px;
  height: 18px;
  font-size: 11px;
}

@media (max-width: 520px) {
  .theme-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
