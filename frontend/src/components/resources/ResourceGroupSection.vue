<template>
  <section class="resource-grid-section" :class="{ 'is-priority': group.priority }">
    <div class="group-head" :class="{ done: group.done }">
      <div class="group-copy">
        <h3>{{ group.title }}</h3>
        <p v-if="group.subtitle">{{ group.subtitle }}</p>
      </div>
      <div class="group-head-actions">
        <span>{{ group.items.length }}</span>
        <button
          v-if="group.collapsible"
          type="button"
          class="btn-text group-toggle"
          :aria-expanded="!collapsed"
          @click="$emit('toggle', group.key)"
        >
          {{ collapsed ? '展开' : '收起' }}
        </button>
      </div>
    </div>

    <div v-show="!group.collapsible || !collapsed" class="resource-grid" v-loading="loading">
      <ResourceCard
        v-for="res in group.items"
        :key="res.id"
        :resource="res"
        :is-priority="group.priority && res.id === primaryId"
        @detail="$emit('detail', res)"
        @relearn="$emit('relearn', res)"
      />
      <el-empty
        v-if="group.items.length === 0 && !loading"
        :description="group.emptyText || '暂无资源'"
        :image-size="64"
      />
    </div>
  </section>
</template>

<script setup>
import ResourceCard from './ResourceCard.vue'

defineProps({
  group: { type: Object, required: true },
  collapsed: { type: Boolean, default: false },
  loading: { type: Boolean, default: false },
  primaryId: { type: [Number, String], default: null }
})

defineEmits(['toggle', 'detail', 'relearn'])
</script>

<style scoped>
.resource-grid-section {
  display: grid;
  gap: 12px;
}

.group-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.group-copy {
  display: grid;
  gap: 4px;
  min-width: 0;
}

.group-copy h3 {
  margin: 0;
  font-size: 1.05rem;
}

.group-copy p {
  margin: 0;
  color: var(--ink-soft);
  font-size: 0.8rem;
  line-height: 1.5;
}

.group-head-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.group-head-actions span {
  display: inline-flex;
  align-items: center;
  min-height: 26px;
  padding: 0 10px;
  border-radius: 999px;
  background: var(--surface-muted);
  border: 1px solid var(--line-default);
  color: var(--ink-soft);
  font-size: 0.72rem;
  font-variant-numeric: tabular-nums;
}

.resource-grid-section.is-priority .group-head-actions span {
  background: var(--accent-soft);
  color: var(--accent-600);
  border-color: transparent;
}

.group-head.done .group-copy h3 {
  color: var(--ink-soft);
}

.resource-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 14px;
  min-height: 80px;
}

.group-toggle {
  min-height: 28px;
  font-size: 0.76rem;
}
</style>
