<template>
  <section class="tree-panel">
    <header class="tree-toolbar">
      <div>
        <strong>探索路径</strong>
        <span>{{ cards.length }} 张卡片</span>
      </div>
      <div class="tree-tools">
        <el-button circle size="small" aria-label="放大" @click="zoomBy(0.12)"><el-icon><Plus /></el-icon></el-button>
        <el-button circle size="small" aria-label="缩小" @click="zoomBy(-0.12)"><el-icon><Minus /></el-icon></el-button>
        <el-button circle size="small" aria-label="重置视图" @click="resetViewport"><el-icon><RefreshLeft /></el-icon></el-button>
      </div>
    </header>

    <div class="tree-viewport" @wheel.prevent="onWheel" @pointerdown="startDrag" @pointermove="drag" @pointerup="endDrag" @pointerleave="endDrag">
      <svg class="tree-svg" :viewBox="`0 0 ${canvasSize.width} ${canvasSize.height}`" role="img" aria-label="知识探索树">
        <g :transform="`translate(${transform.x} ${transform.y}) scale(${transform.scale})`">
          <path v-for="edge in edges" :key="`${edge.from.id}-${edge.to.id}`" class="tree-edge" :d="edge.path" />
          <g
            v-for="node in layoutNodes"
            :key="node.id"
            class="tree-node"
            :class="{ selected: node.id === selectedId, root: node.depth === 0 }"
            :transform="`translate(${node.x} ${node.y})`"
            @pointerdown.stop
            @click.stop="$emit('select', node.id)"
          >
            <rect :width="nodeWidth" :height="nodeHeight" rx="15" />
            <text class="node-depth" x="14" y="19">{{ node.depth === 0 ? '根卡片' : `第 ${node.depth} 层` }}</text>
            <text class="node-title" x="14" y="42">{{ clip(node.title, 17) }}</text>
            <text class="node-summary" x="14" y="61">{{ clip(node.summary || '继续探索这个知识点', 21) }}</text>
            <g v-if="childrenMap[node.id]?.length" class="collapse-toggle" :transform="`translate(${nodeWidth - 22} 13)`" @click.stop="$emit('toggle', node.id)">
              <circle r="10" />
              <text text-anchor="middle" y="4">{{ collapsedIds.includes(node.id) ? '+' : '−' }}</text>
            </g>
            <text v-if="node.keywords?.length" class="node-tags" x="14" y="86">{{ node.keywords.slice(0, 2).join(' · ') }}</text>
            <title>{{ node.summary || node.source_content }}</title>
          </g>
        </g>
      </svg>
    </div>
    <p class="tree-hint">拖拽平移，滚轮缩放；点击卡片查看分支对话。</p>
  </section>
</template>

<script setup>
import { computed, ref } from 'vue'

const props = defineProps({
  cards: { type: Array, default: () => [] },
  selectedId: { type: Number, default: null },
  collapsedIds: { type: Array, default: () => [] }
})
defineEmits(['select', 'toggle'])

const nodeWidth = 212
const nodeHeight = 102
const layerGap = 72
const rowGap = 34
const transform = ref({ x: 34, y: 34, scale: 0.86 })
const dragging = ref(null)

const childrenMap = computed(() => {
  const map = {}
  for (const card of props.cards) {
    if (card.parent_id) (map[card.parent_id] ||= []).push(card)
  }
  Object.values(map).forEach(items => items.sort((a, b) => (a.sort_order || 0) - (b.sort_order || 0)))
  return map
})
const roots = computed(() => props.cards.filter(card => !card.parent_id).sort((a, b) => a.id - b.id))
const visibleCards = computed(() => {
  const result = []
  const walk = (card) => {
    result.push(card)
    if (!props.collapsedIds.includes(card.id)) (childrenMap.value[card.id] || []).forEach(walk)
  }
  roots.value.forEach(walk)
  return result
})
const layoutNodes = computed(() => {
  const positions = new Map()
  let row = 0
  const place = (card) => {
    const children = props.collapsedIds.includes(card.id) ? [] : (childrenMap.value[card.id] || [])
    if (!children.length) return positions.set(card.id, row++).get(card.id)
    const rows = children.map(place)
    return positions.set(card.id, (rows[0] + rows[rows.length - 1]) / 2).get(card.id)
  }
  roots.value.forEach(place)
  return visibleCards.value.map(card => ({
    ...card,
    x: (card.depth || 0) * (nodeWidth + layerGap),
    y: positions.get(card.id) * (nodeHeight + rowGap)
  }))
})
const canvasSize = computed(() => ({
  width: Math.max(700, Math.max(0, ...layoutNodes.value.map(node => node.x + nodeWidth)) + 80),
  height: Math.max(360, Math.max(0, ...layoutNodes.value.map(node => node.y + nodeHeight)) + 80)
}))
const edges = computed(() => {
  const byId = Object.fromEntries(layoutNodes.value.map(node => [node.id, node]))
  return layoutNodes.value.filter(node => node.parent_id && byId[node.parent_id]).map(node => {
    const from = byId[node.parent_id]
    const startX = from.x + nodeWidth
    const startY = from.y + nodeHeight / 2
    const endX = node.x
    const endY = node.y + nodeHeight / 2
    return { from, to: node, path: `M ${startX} ${startY} C ${startX + 34} ${startY}, ${endX - 34} ${endY}, ${endX} ${endY}` }
  })
})

function clip(text, size) { const value = String(text || ''); return value.length > size ? `${value.slice(0, size)}…` : value }
function zoomBy(delta) { transform.value.scale = Math.min(1.5, Math.max(0.45, transform.value.scale + delta)) }
function resetViewport() { transform.value = { x: 34, y: 34, scale: 0.86 } }
function onWheel(event) { zoomBy(event.deltaY > 0 ? -0.08 : 0.08) }
function startDrag(event) {
  dragging.value = { x: event.clientX, y: event.clientY, startX: transform.value.x, startY: transform.value.y }
  event.currentTarget.setPointerCapture?.(event.pointerId)
}
function drag(event) {
  if (!dragging.value) return
  transform.value.x = dragging.value.startX + event.clientX - dragging.value.x
  transform.value.y = dragging.value.startY + event.clientY - dragging.value.y
}
function endDrag() { dragging.value = null }
</script>

<style scoped>
.tree-panel { display:grid; grid-template-rows:auto minmax(0,1fr) auto; min-height:0; border:1px solid var(--color-border); border-radius:18px; overflow:hidden; background:var(--surface-strong); box-shadow:var(--shadow-soft); }
.tree-toolbar { display:flex; align-items:center; justify-content:space-between; gap:12px; padding:13px 14px; border-bottom:1px solid var(--color-border); }.tree-toolbar strong { display:block; color:var(--ink-strong); font-size:.92rem; }.tree-toolbar span,.tree-hint { color:var(--ink-faint); font-size:.74rem; }.tree-tools { display:flex; gap:5px; }
.tree-viewport { min-height:0; overflow:hidden; cursor:grab; touch-action:none; background:radial-gradient(circle at 12% 15%, rgba(var(--brand-rgb), .14), transparent 36%), var(--surface-muted); }.tree-viewport:active { cursor:grabbing; }.tree-svg { width:100%; min-width:680px; min-height:310px; height:100%; display:block; }.tree-edge { stroke:rgba(var(--brand-rgb),.36); stroke-width:2; fill:none; }.tree-node { cursor:pointer; }.tree-node rect { fill:rgba(255,255,255,.95); stroke:var(--color-border); stroke-width:1.2; transition:.18s ease; }.tree-node:hover rect { stroke:var(--brand-500); stroke-width:1.9; }.tree-node.selected rect { fill:var(--brand-soft); stroke:var(--brand-500); stroke-width:2.5; }.tree-node.root rect { fill:#fff8e8; }.node-depth { fill:var(--ink-faint); font-size:10px; font-weight:700; }.node-title { fill:var(--ink-strong); font-size:13px; font-weight:700; }.node-summary { fill:var(--ink-soft); font-size:10px; }.node-tags { fill:var(--brand-700); font-size:10px; }.collapse-toggle circle { fill:#fff; stroke:var(--color-border); }.collapse-toggle text { fill:var(--ink-soft); font-size:12px; font-weight:700; }.tree-hint { margin:0; padding:9px 14px; border-top:1px solid var(--color-border); }
</style>
