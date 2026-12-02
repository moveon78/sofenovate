/**
 * Global appearance themes.
 * Each id maps to [data-theme="<id>"] tokens in styles/themes.css.
 *
 * Palettes aim for quiet study atmospheres:
 * - Muted brand (gray undertone)
 * - Soft bronze / stone / sage accents (low chroma)
 * - Nearly neutral surfaces
 */

export const THEME_STORAGE_KEY = 'slp-theme'
export const DEFAULT_THEME_ID = 'parchment'

/** @typedef {{ id: string, name: string, tagline: string, description: string, swatches: string[], mode?: 'light' | 'dark' }} ThemeMeta */

/** @type {ThemeMeta[]} */
export const themes = [
  {
    id: 'parchment',
    name: '羊皮纸',
    tagline: 'Stone · Teal · Bronze',
    description: '暖石底 + 灰调青绿主色 + 柔和青铜强调，安静阅读感',
    swatches: ['#f5f2ec', '#376460', '#9c7c58'],
    mode: 'light',
  },
  {
    id: 'ocean',
    name: '海雾',
    tagline: 'Mist · Slate Blue · Stone',
    description: '冷雾灰底 + 沉稳石板蓝 + 暖石强调，克制专业',
    swatches: ['#f1f3f6', '#3a608a', '#947c68'],
    mode: 'light',
  },
  {
    id: 'forest',
    name: '松岚',
    tagline: 'Sage · Forest · Clay',
    description: '柔鼠尾草绿底 + 低饱和松绿 + 陶土色点缀',
    swatches: ['#f1f4f1', '#3d6b4f', '#947058'],
    mode: 'light',
  },
  {
    id: 'sakura',
    name: '樱霞',
    tagline: 'Blush · Dusty Rose · Sage',
    description: '淡粉雾底 + 雾玫瑰主色 + 鼠尾草互补（非霓虹红）',
    swatches: ['#f6f1f2', '#9c5a6a', '#5f7a6e'],
    mode: 'light',
  },
  {
    id: 'indigo',
    name: '墨靛',
    tagline: 'Slate · Muted Indigo · Taupe',
    description: '冷石板底 + 低饱和靛蓝 + 暖褐金学术强调',
    swatches: ['#f1f2f6', '#545f8a', '#9c8460'],
    mode: 'light',
  },
  {
    id: 'night',
    name: '夜读',
    tagline: 'Charcoal · Cream · Steel',
    description: '深炭分层 + 暖奶油灯色主操作 + 雾钢蓝三级强调',
    swatches: ['#12141a', '#c4a574', '#7a8fa6'],
    mode: 'dark',
  },
]

export function isValidThemeId(id) {
  return themes.some((t) => t.id === id)
}

export function getThemeMeta(id) {
  return themes.find((t) => t.id === id) || themes[0]
}
