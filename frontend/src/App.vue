<template>
  <AppLayout v-if="route.meta.requiresAuth && !route.meta.bare">
    <router-view v-slot="{ Component, route: currentRoute }">
      <transition name="page-shell" mode="out-in">
        <component :is="Component" :key="currentRoute.path" />
      </transition>
    </router-view>
  </AppLayout>
  <router-view v-else v-slot="{ Component, route: currentRoute }">
    <transition name="page-shell" mode="out-in">
      <component :is="Component" :key="currentRoute.path" />
    </transition>
  </router-view>
</template>

<script setup>
import { useRoute } from 'vue-router'
import AppLayout from './layouts/AppLayout.vue'

const route = useRoute()
</script>

<style scoped>
.page-shell-enter-active {
  transition:
    opacity 360ms cubic-bezier(0.16, 1, 0.3, 1),
    transform 420ms cubic-bezier(0.22, 1.2, 0.36, 1),
    filter 320ms cubic-bezier(0.16, 1, 0.3, 1);
}
.page-shell-leave-active {
  transition:
    opacity 220ms cubic-bezier(0.4, 0, 1, 1),
    transform 240ms cubic-bezier(0.4, 0, 1, 1),
    filter 200ms ease;
}

.page-shell-enter-from {
  opacity: 0;
  transform: translateY(14px) scale(0.99);
  filter: blur(4px);
}

.page-shell-leave-to {
  opacity: 0;
  transform: translateY(-8px) scale(0.995);
  filter: blur(2px);
}

@media (prefers-reduced-motion: reduce) {
  .page-shell-enter-active,
  .page-shell-leave-active {
    transition: none;
  }
  .page-shell-enter-from,
  .page-shell-leave-to {
    opacity: 1;
    transform: none;
    filter: none;
  }
}
</style>
