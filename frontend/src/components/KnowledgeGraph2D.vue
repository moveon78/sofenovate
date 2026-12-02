<template>
  <section class="graph2d-shell" aria-label="二维课程知识图谱">
    <div class="graph2d-note">二维结构图 · 点击节点查看详情</div>
    <div class="graph2d-controls" role="toolbar" aria-label="二维图谱缩放控制">
      <button type="button" aria-label="缩小图谱" title="缩小" :disabled="zoom <= minZoom" @click="zoomOut">−</button>
      <output aria-live="polite">{{ Math.round(zoom * 100) }}%</output>
      <button type="button" class="fit-control" title="适配当前画布" @click="fitGraph">适配</button>
      <button type="button" aria-label="放大图谱" title="放大" :disabled="zoom >= maxZoom" @click="zoomIn">＋</button>
    </div>
    <div
      ref="graphScroll"
      class="graph2d-scroll"
      :class="{ 'is-panning': isPanning }"
      @wheel="handleWheel"
      @pointerdown="startPan"
      @pointermove="panGraph"
      @pointerup="endPan"
      @pointercancel="endPan"
    >
      <div class="graph2d-scene" :style="sceneStyle">
        <svg class="graph2d-canvas" :style="svgStyle" :viewBox="`0 0 ${canvas.width} ${canvas.height}`" role="img">
          <path v-for="link in renderedLinks" :key="`${link.source}-${link.target}`" :d="link.path" class="graph2d-link" :class="{ 'is-muted': activeNodeId && !link.isRelated, 'is-active': link.isRelated }" :stroke="link.color" />
          <g v-for="node in positionedNodes" :key="node.id" class="graph2d-node" :class="[`type-${node.type}`, { 'is-active': node.id === activeNodeId, 'is-muted': activeNodeId && !node.isRelated }]" :transform="`translate(${node.x}, ${node.y})`" tabindex="0" role="button" @click="$emit('select', node.raw)" @keydown.enter.prevent="$emit('select', node.raw)">
            <rect :x="-node.width / 2" y="-24" :width="node.width" height="48" rx="12" /><circle :cx="-node.width / 2 + 16" cy="0" r="5" /><text x="-18" y="5">{{ node.label }}</text>
          </g>
          <text v-if="!positionedNodes.length" x="550" y="300" text-anchor="middle" class="graph2d-empty">暂无可展示的知识节点</text>
        </svg>
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, nextTick, onMounted, ref, watch } from 'vue'
const props = defineProps({ nodes: { type: Array, default: () => [] }, links: { type: Array, default: () => [] }, activeNodeId: { type: String, default: '' } })
defineEmits(['select'])
const minZoom = 0.55
const maxZoom = 1.75
const zoomStep = 0.15
const zoom = ref(1)
const graphScroll = ref(null)
const isPanning = ref(false)
let panStart = null
const typeOrder = { root: 0, chapter: 1, topic: 2, practice: 3, path: 3 }
const typeColor = { root: '#4f87d6', chapter: '#36a176', topic: '#5b84e8', practice: '#d18b18', path: '#8b74eb' }
const activeRelations = computed(() => { const ids = new Set(props.activeNodeId ? [props.activeNodeId] : []); props.links.forEach(link => { if (link.source === props.activeNodeId) ids.add(link.target); if (link.target === props.activeNodeId) ids.add(link.source) }); return ids })
const groupedNodes = computed(() => props.nodes.reduce((groups, node) => { const column = typeOrder[node.type] ?? 2; (groups[column] ||= []).push(node); return groups }, {}))
const canvas = computed(() => ({ width: 1120, height: Math.max(620, Math.max(6, ...Object.values(groupedNodes.value).map(items => items.length)) * 82 + 130) }))
const positionedNodes = computed(() => { const positions = []; const xByColumn = [115, 355, 625, 900]; Object.entries(groupedNodes.value).forEach(([columnKey, nodes]) => { const gap = Math.max(72, (canvas.value.height - 110) / Math.max(nodes.length, 1)); nodes.forEach((node, index) => { const full = String(node.label || '未命名节点'); positions.push({ id: node.id, raw: node, label: full.length > 15 ? `${full.slice(0, 14)}…` : full, x: xByColumn[Number(columnKey)] || 625, y: 65 + gap * (index + .5), width: Math.min(190, Math.max(112, full.length * 15 + 38)), type: node.type || 'topic', isRelated: activeRelations.value.has(node.id) }) }) }); return positions })
const renderedLinks = computed(() => { const positions = new Map(positionedNodes.value.map(node => [node.id, node])); return props.links.map(link => { const source = positions.get(link.source), target = positions.get(link.target); if (!source || !target) return null; const startX = source.x + source.width / 2, endX = target.x - target.width / 2, middle = (startX + endX) / 2; return { ...link, color: link.color || typeColor[target.type] || '#95a4ba', isRelated: activeRelations.value.has(link.source) && activeRelations.value.has(link.target), path: `M ${startX} ${source.y} C ${middle} ${source.y}, ${middle} ${target.y}, ${endX} ${target.y}` } }).filter(Boolean) })
const sceneStyle = computed(() => ({
  width: `max(100%, ${Math.round(canvas.value.width * zoom.value)}px)`,
  minHeight: `max(100%, ${Math.round(canvas.value.height * zoom.value)}px)`
}))
const svgStyle = computed(() => ({
  width: `${Math.round(canvas.value.width * zoom.value)}px`,
  height: `${Math.round(canvas.value.height * zoom.value)}px`
}))

function setZoom(value) {
  zoom.value = Math.round(Math.min(maxZoom, Math.max(minZoom, value)) * 100) / 100
}

function zoomIn() {
  setZoom(zoom.value + zoomStep)
}

function zoomOut() {
  setZoom(zoom.value - zoomStep)
}

function fitGraph() {
  const viewport = graphScroll.value
  if (!viewport) return
  const nextZoom = Math.min(
    1,
    Math.max(0, viewport.clientWidth - 52) / canvas.value.width,
    Math.max(0, viewport.clientHeight - 98) / canvas.value.height
  )
  setZoom(nextZoom)
  nextTick(() => {
    viewport.scrollLeft = 0
    viewport.scrollTop = 0
  })
}

function handleWheel(event) {
  if (!event.ctrlKey && !event.metaKey) return
  event.preventDefault()
  setZoom(zoom.value + (event.deltaY < 0 ? zoomStep : -zoomStep))
}

function startPan(event) {
  if (event.button !== 0 || event.target.closest?.('.graph2d-node')) return
  const viewport = graphScroll.value
  if (!viewport) return
  panStart = { id: event.pointerId, x: event.clientX, y: event.clientY, left: viewport.scrollLeft, top: viewport.scrollTop }
  isPanning.value = true
  viewport.setPointerCapture?.(event.pointerId)
}

function panGraph(event) {
  if (!panStart || event.pointerId !== panStart.id || !graphScroll.value) return
  graphScroll.value.scrollLeft = panStart.left - (event.clientX - panStart.x)
  graphScroll.value.scrollTop = panStart.top - (event.clientY - panStart.y)
}

function endPan(event) {
  if (!panStart || event.pointerId !== panStart.id) return
  graphScroll.value?.releasePointerCapture?.(event.pointerId)
  panStart = null
  isPanning.value = false
}

onMounted(() => nextTick(fitGraph))
watch(() => [canvas.value.width, canvas.value.height], () => nextTick(fitGraph))
</script>

<style scoped>
.graph2d-shell { position:relative; min-height:680px; overflow:hidden; border:1px solid rgba(214,221,234,.82); border-radius:20px; background:radial-gradient(circle at 34% 18%,#f8fbff 0,#f6f8fc 42%,#eef2f8 100%); }
.graph2d-note { position:absolute; z-index:2; top:16px; left:18px; padding:7px 10px; color:#62718a; font-size:12px; border:1px solid rgba(213,222,236,.9); border-radius:10px; background:rgba(255,255,255,.9); }
.graph2d-controls { position:absolute; z-index:2; top:16px; right:18px; display:flex; align-items:center; gap:4px; padding:4px; border:1px solid rgba(213,222,236,.94); border-radius:11px; background:rgba(255,255,255,.92); box-shadow:0 6px 18px rgba(78,96,130,.08); }
.graph2d-controls button { min-width:28px; height:28px; padding:0 7px; border:0; border-radius:7px; color:#3d5774; background:transparent; font:700 15px/1 inherit; cursor:pointer; }
.graph2d-controls button:hover:not(:disabled) { color:#276858; background:#e8f2ef; }
.graph2d-controls button:disabled { opacity:.4; cursor:not-allowed; }
.graph2d-controls .fit-control { min-width:auto; font-size:12px; font-weight:650; }
.graph2d-controls output { min-width:43px; color:#5b6b80; text-align:center; font:650 12px var(--font-mono); }
.graph2d-scroll { width:100%; height:680px; overflow:auto; overscroll-behavior:contain; cursor:grab; scrollbar-gutter:stable; }
.graph2d-scroll.is-panning { cursor:grabbing; user-select:none; }
.graph2d-scene { display:grid; place-items:start center; min-width:100%; min-height:100%; padding:72px 26px 26px; box-sizing:border-box; }
.graph2d-canvas { display:block; flex:none; }
.graph2d-link { fill:none; stroke-width:2; opacity:.58; }.graph2d-link.is-muted { opacity:.12; }.graph2d-link.is-active { stroke-width:3; opacity:1; }.graph2d-node { cursor:pointer; outline:none; }.graph2d-node rect { fill:rgba(255,255,255,.96); stroke:#dce5f1; stroke-width:1.2; }.graph2d-node circle { fill:#5b84e8; }.graph2d-node text { fill:#35445b; font-size:13px; font-weight:650; }.graph2d-node.type-root circle{fill:#4f87d6}.graph2d-node.type-chapter circle{fill:#36a176}.graph2d-node.type-practice circle{fill:#d18b18}.graph2d-node.type-path circle{fill:#8b74eb}.graph2d-node.is-muted{opacity:.28}.graph2d-node.is-active rect,.graph2d-node:focus rect,.graph2d-node:hover rect{stroke:#4d78e8;stroke-width:2}.graph2d-empty{fill:#8794a8;font-size:15px}
@media(max-width:960px){.graph2d-shell,.graph2d-scroll{min-height:580px;height:580px}.graph2d-controls{right:12px}.graph2d-note{left:12px}.graph2d-scene{padding:68px 16px 20px}}
</style>
