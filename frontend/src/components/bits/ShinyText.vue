<template>
  <component
    :is="tag"
    class="shiny-text"
    :class="{
      disabled: disabled || reduced,
      once,
      looping: looping && !disabled && !reduced
    }"
    :style="cssVars"
  >
    <slot>{{ text }}</slot>
  </component>
</template>

<script setup>
/**
 * Use sparingly. Default is a one-shot highlight on mount (not infinite scan).
 * Set looping for rare hero accents only.
 */
import { computed, onMounted, ref } from 'vue'

const props = defineProps({
  text: { type: String, default: '' },
  tag: { type: String, default: 'span' },
  speed: { type: Number, default: 2.4 },
  disabled: { type: Boolean, default: false },
  /** Infinite shimmer — avoid on body titles */
  looping: { type: Boolean, default: false },
  /** One-shot sweep on enter (default true when not looping) */
  once: { type: Boolean, default: true },
  color: { type: String, default: '' }
})

const reduced = ref(false)
onMounted(() => {
  reduced.value = window.matchMedia('(prefers-reduced-motion: reduce)').matches
})

const cssVars = computed(() => ({
  '--shiny-duration': `${props.speed}s`,
  ...(props.color ? { color: props.color } : {})
}))
</script>

<style scoped>
.shiny-text {
  display: inline-block;
  color: inherit;
}

/* One-shot: soft brightness pass, not permanent glitter */
.shiny-text.once:not(.disabled):not(.looping) {
  background: linear-gradient(
    105deg,
    currentColor 0%,
    currentColor 40%,
    rgba(255, 255, 255, 0.92) 50%,
    currentColor 60%,
    currentColor 100%
  );
  background-size: 220% 100%;
  -webkit-background-clip: text;
  background-clip: text;
  -webkit-text-fill-color: transparent;
  animation: shiny-once var(--shiny-duration, 2.4s) var(--ease-out-expo, cubic-bezier(0.16, 1, 0.3, 1)) 1 both;
}

.shiny-text.looping:not(.disabled) {
  color: var(--ink-soft);
  background: linear-gradient(
    120deg,
    var(--ink-soft) 0%,
    var(--ink-soft) 40%,
    rgba(255, 255, 255, 0.9) 50%,
    var(--ink-soft) 60%,
    var(--ink-soft) 100%
  );
  background-size: 220% 100%;
  -webkit-background-clip: text;
  background-clip: text;
  -webkit-text-fill-color: transparent;
  animation: shiny-sweep 5.5s linear infinite;
}

.shiny-text.disabled {
  animation: none;
  -webkit-text-fill-color: currentColor;
  background: none;
}

@keyframes shiny-once {
  0% { background-position: 100% 0; opacity: 0.88; }
  70% { background-position: -20% 0; opacity: 1; }
  100% {
    background-position: -100% 0;
    -webkit-text-fill-color: currentColor;
    background: none;
    opacity: 1;
  }
}

@keyframes shiny-sweep {
  0% { background-position: 100% 0; }
  100% { background-position: -100% 0; }
}

@media (prefers-reduced-motion: reduce) {
  .shiny-text {
    animation: none !important;
    -webkit-text-fill-color: currentColor;
    background: none;
  }
}
</style>
