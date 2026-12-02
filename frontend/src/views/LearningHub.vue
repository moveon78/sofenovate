<template>
  <DirectoryLearningPath v-if="isDirectoryMode" />
  <LearningPlanView v-else />
</template>

<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import DirectoryLearningPath from './DirectoryLearningPath.vue'
import LearningPlanView from './LearningPlanView.vue'

const route = useRoute()
const isDirectoryMode = computed(() => Number(route.query.bank_id || route.query.directory_id || 0) > 0)
</script>
