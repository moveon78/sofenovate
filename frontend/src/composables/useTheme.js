import { computed, ref } from 'vue'
import {
  DEFAULT_THEME_ID,
  THEME_STORAGE_KEY,
  getThemeMeta,
  isValidThemeId,
  themes,
} from '../config/themes'

const themeId = ref(DEFAULT_THEME_ID)
let bootstrapped = false

function readStoredTheme() {
  try {
    const raw = localStorage.getItem(THEME_STORAGE_KEY)
    if (raw && isValidThemeId(raw)) return raw
  } catch {
    /* ignore private mode / blocked storage */
  }
  return DEFAULT_THEME_ID
}

/**
 * Apply theme tokens via data-theme on <html>.
 * Safe to call before Vue mounts (also used from index.html bootstrap).
 */
export function applyTheme(id) {
  const next = isValidThemeId(id) ? id : DEFAULT_THEME_ID
  const root = document.documentElement
  root.setAttribute('data-theme', next)

  const meta = getThemeMeta(next)
  root.style.colorScheme = meta.mode === 'dark' ? 'dark' : 'light'

  themeId.value = next
  try {
    localStorage.setItem(THEME_STORAGE_KEY, next)
  } catch {
    /* ignore */
  }
  return next
}

export function initTheme() {
  if (bootstrapped) return themeId.value
  const saved = readStoredTheme()
  applyTheme(saved)
  bootstrapped = true
  return themeId.value
}

/**
 * Reactive theme API for components.
 */
export function useTheme() {
  initTheme()

  return {
    themes,
    themeId,
    currentTheme: computed(() => getThemeMeta(themeId.value)),
    setTheme: applyTheme,
  }
}
