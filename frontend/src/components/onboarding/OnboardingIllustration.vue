<template>
  <svg class="onboarding-illustration" viewBox="0 0 96 96" role="presentation" aria-hidden="true">
    <g v-if="kind === 'score'">
      <circle cx="48" cy="48" r="29" class="fill-soft" />
      <path d="M26 52c5.5-10 14-15 22-15s16.5 5 22 15" class="stroke-main" />
      <path d="M34 51v15a14 14 0 0 0 28 0V51" class="stroke-main" />
      <path d="M40 25h16" class="stroke-subtle" />
      <path d="M48 25v11" class="stroke-subtle" />
      <circle cx="48" cy="61" r="3.5" class="fill-main" />
    </g>

    <g v-else-if="kind === 'advance'">
      <rect x="22" y="29" width="52" height="42" rx="16" class="fill-soft" />
      <path d="M32 58l10-11 11 8 13-18" class="stroke-main" />
      <circle cx="65" cy="37" r="5" class="fill-accent" />
      <path d="M28 22c5-4 10-6 16-6" class="stroke-subtle" />
      <path d="M52 18c6 0 12 2 16 6" class="stroke-subtle" />
    </g>

    <g v-else-if="kind === 'understand'">
      <circle cx="48" cy="48" r="27" class="fill-soft" />
      <path d="M39 34h18a9 9 0 0 1 0 18H49l-8 10v-10h-2a9 9 0 1 1 0-18Z" class="stroke-main" />
      <circle cx="45" cy="43" r="2.5" class="fill-main" />
      <circle cx="53" cy="43" r="2.5" class="fill-main" />
      <path d="M38 22c4-3 8-5 12-5" class="stroke-subtle" />
      <path d="M56 19c4 .5 8 2.4 12 5" class="stroke-subtle" />
    </g>

    <g v-else-if="kind === 'momentum'">
      <circle cx="48" cy="48" r="30" class="fill-soft" />
      <path d="M48 29v19l13 8" class="stroke-main" />
      <path d="M27 49a21 21 0 1 0 6-14" class="stroke-main" />
      <path d="m24 31 8 1-1 8" class="stroke-subtle" />
      <circle cx="48" cy="48" r="4" class="fill-accent" />
    </g>

    <g v-else>
      <circle cx="48" cy="48" r="28" class="fill-soft" />
      <path d="M31 54c6-11 13-16 17-16s11 5 17 16" class="stroke-main" />
      <circle cx="48" cy="40" r="7" class="fill-accent" />
    </g>
  </svg>
</template>

<script setup>
defineProps({
  kind: {
    type: String,
    default: 'score'
  }
})
</script>

<style scoped>
.onboarding-illustration {
  width: 82px;
  height: 82px;
}

.fill-soft {
  fill: var(--surface-base);
}

.fill-main {
  fill: currentColor;
}

.fill-accent {
  fill: var(--surface-base);
  stroke: currentColor;
  stroke-width: 2.2;
}

.stroke-main,
.stroke-subtle {
  fill: none;
  stroke: currentColor;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.stroke-main {
  stroke-width: 3.2;
}

.stroke-subtle {
  stroke-width: 2.2;
  opacity: 0.55;
}
</style>
