<template>
  <div class="empty-state">
    <strong>{{ title }}</strong>
    <p v-if="description">{{ description }}</p>
    <button
      v-if="actionLabel"
      type="button"
      class="btn-primary"
      @click="$emit('action')"
    >
      {{ actionLabel }}
    </button>
  </div>
</template>

<script setup>
defineProps({
  title: { type: String, default: '暂无内容' },
  description: { type: String, default: '' },
  actionLabel: { type: String, default: '' }
})

defineEmits(['action'])
</script>
