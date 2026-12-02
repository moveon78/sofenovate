<template>
  <div class="guide-spirit" :class="[`variant-${variant}`, `mood-${mood}`]" aria-hidden="true">
    <svg viewBox="0 0 240 240" class="guide-spirit__svg" role="presentation">
      <defs>
        <linearGradient id="guide-body" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stop-color="#dff0e5" />
          <stop offset="100%" stop-color="#9ebdae" />
        </linearGradient>
        <linearGradient id="guide-shadow" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stop-color="#4f7468" />
          <stop offset="100%" stop-color="#87a596" />
        </linearGradient>
        <linearGradient id="guide-accent" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stop-color="#b9d4c5" />
          <stop offset="100%" stop-color="#edf5ef" />
        </linearGradient>
      </defs>

      <g class="orbit-group">
        <path
          class="orbit orbit-outer"
          d="M44 122c0-41 33-74 74-74 29 0 55 17 67 43"
          fill="none"
          stroke="#d6e4db"
          stroke-width="4"
          stroke-linecap="round"
        />
        <path
          class="orbit orbit-inner"
          d="M66 177c15 11 33 17 52 17 39 0 71-25 82-61"
          fill="none"
          stroke="#dce8e1"
          stroke-width="3.5"
          stroke-linecap="round"
        />
        <circle class="orbit-dot dot-a" cx="58" cy="94" r="6" fill="#c9ddd1" />
        <circle class="orbit-dot dot-b" cx="180" cy="78" r="6.5" fill="#bfd6c8" />
        <circle class="orbit-dot dot-c" cx="191" cy="152" r="7" fill="#eff5f1" />
      </g>

      <g class="spirit-group">
        <path
          class="spirit-tail"
          d="M89 156c-16 10-25 23-26 38 14-6 25-14 33-26"
          fill="#cfe1d7"
        />
        <path
          class="spirit-body"
          d="M76 118c0-35 24-59 55-59 30 0 53 22 53 54 0 38-26 63-59 63-28 0-49-22-49-58Z"
          fill="url(#guide-body)"
        />
        <path
          class="spirit-facet spirit-facet-a"
          d="M98 79c10-13 24-20 41-20 16 0 29 5 40 14-12 0-22 3-31 9-12 7-23 18-31 34-8-12-14-24-19-37Z"
          fill="#f7fbf8"
        />
        <path
          class="spirit-facet spirit-facet-b"
          d="M114 177c18-8 35-23 50-45 2 8 3 15 3 22 0 29-22 48-53 48-9 0-18-2-27-6 7-8 16-14 27-19Z"
          fill="#b4cbbe"
        />
        <path
          class="spirit-ring"
          d="M72 111c13-38 42-62 76-62 12 0 24 3 34 8"
          fill="none"
          stroke="url(#guide-shadow)"
          stroke-width="7"
          stroke-linecap="round"
        />
        <g class="spirit-face">
          <ellipse class="spirit-eye eye-left" cx="117" cy="121" rx="6.4" ry="8.8" fill="#203746" />
          <ellipse class="spirit-eye eye-right" cx="144" cy="118" rx="6.4" ry="8.8" fill="#203746" />
          <circle cx="115" cy="118" r="1.8" fill="#fff" />
          <circle cx="142" cy="115" r="1.8" fill="#fff" />
          <path class="spirit-mouth" d="M124 139c6 3 12 3 17 0" fill="none" stroke="#51786c" stroke-width="2.4" stroke-linecap="round" />
        </g>
      </g>

      <g v-if="variant !== 'rail'" class="badge-group">
        <path d="M170 48h24c7 0 12 5 12 12v10c0 7-5 12-12 12h-24z" fill="url(#guide-accent)" />
        <path d="M176 54h10l5 10-5 10h-10l-5-10z" fill="#8eac9f" opacity="0.78" />
      </g>
    </svg>
  </div>
</template>

<script setup>
defineProps({
  variant: {
    type: String,
    default: 'hero'
  },
  mood: {
    type: String,
    default: 'guide'
  }
})
</script>

<style scoped>
.guide-spirit {
  position: relative;
  width: 100%;
  max-width: 220px;
  aspect-ratio: 1;
  filter: drop-shadow(0 14px 24px rgba(33, 59, 49, 0.08));
}

.guide-spirit__svg {
  width: 100%;
  height: 100%;
  overflow: visible;
}

.variant-hero {
  max-width: 188px;
}

.variant-rail {
  max-width: 112px;
}

.variant-dialog {
  max-width: 92px;
}

.spirit-group,
.orbit-group,
.badge-group {
  transform-origin: 120px 120px;
}

.spirit-group {
  animation: floatSoft 3.2s ease-in-out infinite;
}

.orbit-group {
  animation: orbitTurn 18s linear infinite;
}

.badge-group {
  animation: badgeDrift 5s ease-in-out infinite;
}

.orbit {
  opacity: 0.86;
}

.orbit-dot {
  transform-origin: center;
}

.spirit-eye,
.spirit-mouth {
  transition: transform 220ms cubic-bezier(0.2, 0.8, 0.2, 1);
  transform-origin: center;
}

.guide-spirit.mood-guide .spirit-eye,
.guide-spirit.mood-guide .spirit-mouth {
  transform: translateX(1px);
}

.guide-spirit.mood-observe .spirit-eye,
.guide-spirit.mood-observe .spirit-mouth {
  transform: translateX(2px) translateY(1px);
}

.guide-spirit.mood-assist .spirit-eye,
.guide-spirit.mood-assist .spirit-mouth {
  transform: translateX(-1px);
}

.guide-spirit.mood-focus .spirit-eye,
.guide-spirit.mood-focus .spirit-mouth {
  transform: translateY(-1px);
}

.guide-spirit.mood-celebrate .spirit-group {
  animation-duration: 2.6s;
}

@keyframes floatSoft {
  0%,
  100% {
    transform: translate3d(0, 0, 0);
  }
  50% {
    transform: translate3d(0, -4px, 0);
  }
}

@keyframes orbitTurn {
  0% {
    transform: rotate(0deg);
  }
  100% {
    transform: rotate(360deg);
  }
}

@keyframes badgeDrift {
  0%,
  100% {
    transform: translate3d(0, 0, 0);
  }
  50% {
    transform: translate3d(-1px, -3px, 0);
  }
}

@media (prefers-reduced-motion: reduce) {
  .spirit-group,
  .orbit-group,
  .badge-group {
    animation: none;
  }
}
</style>
