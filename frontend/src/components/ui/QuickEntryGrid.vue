<template>
  <div class="quick-entry-grid">
    <button
      v-for="item in items"
      :key="item.path || item.label"
      type="button"
      class="quick-entry-card"
      @click="$emit('select', item)"
    >
      <div class="entry-icon">
        <el-icon v-if="item.icon"><component :is="item.icon" /></el-icon>
        <span v-else>{{ item.emoji || '·' }}</span>
      </div>
      <strong>{{ item.label }}</strong>
      <p v-if="item.hint">{{ item.hint }}</p>
    </button>
  </div>
</template>

<script setup>
defineProps({
  items: {
    type: Array,
    default: () => []
  }
})

defineEmits(['select'])
</script>
