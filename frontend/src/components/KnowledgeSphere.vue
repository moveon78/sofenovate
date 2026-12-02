<template>
  <div class="sphere-shell" :class="{ 'is-ready': ready }">
    <div ref="canvasHost" class="sphere-canvas"></div>
    <div class="sphere-overlay top">
      <div class="title-block">
        <strong>{{ title }}</strong>
        <p>{{ subtitle }}</p>
      </div>
      <el-tag effect="dark" type="primary">{{ nodes.length }} 个知识节点</el-tag>
    </div>

    <div class="sphere-overlay bottom">
      <div class="legend-block">
        <div class="legend">
          <span v-for="item in legendItems" :key="item.type">
            <i :style="{ background: item.color }"></i>{{ item.label }}
          </span>
        </div>
        <div class="legend status-legend">
          <span v-for="item in statusLegend" :key="item.key">
            <i :style="{ background: item.color }"></i>{{ item.label }}
          </span>
        </div>
      </div>
      <div class="hint">拖拽旋转 · 滚轮缩放 · 点击节点查看详情</div>
    </div>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as THREE from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'

const props = defineProps({
  nodes: { type: Array, default: () => [] },
  links: { type: Array, default: () => [] },
  title: { type: String, default: '知识图谱球体' },
  subtitle: { type: String, default: '围绕核心课程构建的立体知识结构' },
  activeNodeId: { type: String, default: '' }
})

const emit = defineEmits(['select'])

const canvasHost = ref(null)
const ready = ref(false)

const legendItems = computed(() => [
  { type: 'root', label: '课程核心', color: '#e8e4dc' },
  { type: 'chapter', label: '章节结构', color: '#6b8fad' },
  { type: 'topic', label: '知识点', color: '#6a9a78' },
  { type: 'practice', label: '练习专题', color: '#b39268' },
  { type: 'path', label: '学习阶段', color: '#8a8fb0' }
])
const statusLegend = computed(() => [
  { key: 'unstarted', label: '未开始', color: '#8a8680' },
  { key: 'weak', label: '需回补', color: '#b39268' },
  { key: 'building', label: '练习中', color: '#6b8fad' },
  { key: 'strong', label: '掌握较好', color: '#6a9a78' }
])

let scene
let camera
let renderer
let controls
let graphGroup
let shellGroup
let coreGroup
let dust
let animationFrame = 0
let clock = null
let themeObserver = null
let hoveredId = ''
let pointerDown = null

const nodeMeshes = new Map()
const labelSprites = new Map()
const pulseMeshes = []
const raycaster = new THREE.Raycaster()
const pointer = new THREE.Vector2()

onMounted(() => {
  clock = new THREE.Clock()
  initScene()
  buildStructure()
  buildGraph()
  applyTheme()
  animate()
  ready.value = true
  window.addEventListener('resize', handleResize)
  themeObserver = new MutationObserver(() => {
    applyTheme()
    buildGraph()
  })
  themeObserver.observe(document.documentElement, {
    attributes: true,
    attributeFilter: ['data-theme', 'style', 'class']
  })
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  themeObserver?.disconnect()
  themeObserver = null
  cancelAnimationFrame(animationFrame)
  disposeScene()
})

watch(() => [props.nodes, props.links], () => {
  buildGraph()
}, { deep: true })

watch(() => props.activeNodeId, () => {
  highlightActiveNode()
})

function readTheme() {
  const styles = getComputedStyle(document.documentElement)
  const isDark = styles.getPropertyValue('color-scheme').trim() === 'dark'
    || document.documentElement.getAttribute('data-theme') === 'night'
  const brand = styles.getPropertyValue('--brand-rgb').trim() || '55, 100, 96'
  const accent = styles.getPropertyValue('--accent-rgb').trim() || '156, 124, 88'
  const page = styles.getPropertyValue('--layer-page').trim() || (isDark ? '#12141a' : '#f5f2ec')
  const layer1 = styles.getPropertyValue('--layer-1').trim() || (isDark ? '#1b1e26' : '#fdfcfa')
  return {
    isDark,
    brand,
    accent,
    page,
    layer1,
    inkStrong: styles.getPropertyValue('--ink-strong').trim() || (isDark ? '#eeeae3' : '#1c1b19'),
    inkSoft: styles.getPropertyValue('--ink-soft').trim() || (isDark ? '#8e8980' : '#6b6760')
  }
}

function initScene() {
  const host = canvasHost.value
  const width = host.clientWidth || 900
  const height = host.clientHeight || 620

  scene = new THREE.Scene()

  // Wider FOV + deep far plane so pull-back feels like falling into void
  camera = new THREE.PerspectiveCamera(48, width / height, 0.08, 280)
  camera.position.set(0.2, 0.6, 13.5)

  renderer = new THREE.WebGLRenderer({
    antialias: true,
    alpha: false,
    powerPreference: 'high-performance'
  })
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2))
  renderer.setSize(width, height)
  renderer.outputColorSpace = THREE.SRGBColorSpace || undefined
  if ('toneMapping' in renderer) {
    renderer.toneMapping = THREE.ACESFilmicToneMapping
    renderer.toneMappingExposure = 1.12
  }
  host.innerHTML = ''
  host.appendChild(renderer.domElement)

  // Soft cosmic lighting — airy, brand-tinted, not pure black
  const hemi = new THREE.HemisphereLight('#e8f0f2', '#2a3a42', 0.85)
  hemi.name = 'hemi'
  const key = new THREE.DirectionalLight('#ffffff', 1.15)
  key.position.set(8, 10, 12)
  key.name = 'key'
  const fill = new THREE.DirectionalLight('#a8c4c0', 0.55)
  fill.position.set(-10, -2, 4)
  fill.name = 'fill'
  const rim = new THREE.PointLight('#d4b896', 22, 50, 1.8)
  rim.position.set(-8, -4, -10)
  rim.name = 'rim'
  const rim2 = new THREE.PointLight('#6a9eb0', 18, 42, 1.9)
  rim2.position.set(9, 3, -8)
  rim2.name = 'rim2'
  const coreLight = new THREE.PointLight('#7ab8b0', 20, 16, 1.6)
  coreLight.position.set(0, 0, 0)
  coreLight.name = 'coreLight'
  scene.add(hemi, key, fill, rim, rim2, coreLight)

  graphGroup = new THREE.Group()
  shellGroup = new THREE.Group()
  coreGroup = new THREE.Group()
  graphGroup.add(shellGroup)
  graphGroup.add(coreGroup)
  scene.add(graphGroup)

  dust = createDustField()
  scene.add(dust)

  // Distant star dome (very far, for deep zoom-out)
  const farStars = createFarStarfield()
  farStars.name = 'farStars'
  scene.add(farStars)

  controls = new OrbitControls(camera, renderer.domElement)
  controls.enableDamping = true
  controls.dampingFactor = 0.048
  controls.autoRotate = true
  controls.autoRotateSpeed = 0.38
  // Allow much closer and much farther zoom (user: 缩得足够小)
  controls.minDistance = 3.2
  controls.maxDistance = 62
  controls.enablePan = false
  controls.rotateSpeed = 0.68
  controls.zoomSpeed = 1.25

  renderer.domElement.addEventListener('pointermove', onPointerMove)
  renderer.domElement.addEventListener('pointerdown', onPointerDown)
  renderer.domElement.addEventListener('pointerup', onPointerUp)
}

function disposeScene() {
  controls?.dispose()
  renderer?.domElement?.removeEventListener('pointermove', onPointerMove)
  renderer?.domElement?.removeEventListener('pointerdown', onPointerDown)
  renderer?.domElement?.removeEventListener('pointerup', onPointerUp)
  scene?.traverse((obj) => {
    if (obj.geometry) obj.geometry.dispose?.()
    if (obj.material) {
      if (Array.isArray(obj.material)) obj.material.forEach((m) => disposeMaterial(m))
      else disposeMaterial(obj.material)
    }
  })
  renderer?.dispose()
  scene?.clear()
}

function disposeMaterial(material) {
  material.map?.dispose?.()
  material.dispose?.()
}

function voidBackground(theme) {
  // Soft aurora well — dimensional, not pitch-black
  if (theme.isDark) return new THREE.Color('#121820')
  return new THREE.Color('#1a2830')
}

function applyTheme() {
  if (!scene || !renderer) return
  const t = readTheme()
  const bg = voidBackground(t)
  scene.background = bg
  // Lighter fog keeps space open while retaining depth
  scene.fog = new THREE.FogExp2(bg.getHex(), 0.009)
  renderer.setClearColor(bg, 1)
  renderer.toneMappingExposure = t.isDark ? 1.05 : 1.15

  const hemi = scene.getObjectByName('hemi')
  if (hemi) {
    hemi.color.set(t.isDark ? '#c8d4dc' : '#e8f2f0')
    hemi.groundColor.set(t.isDark ? '#1a2430' : '#2a3a40')
    hemi.intensity = t.isDark ? 0.65 : 0.9
  }
  const key = scene.getObjectByName('key')
  if (key) key.intensity = t.isDark ? 1.0 : 1.2
  const fill = scene.getObjectByName('fill')
  if (fill) fill.intensity = t.isDark ? 0.45 : 0.58
  const rim = scene.getObjectByName('rim')
  if (rim) {
    rim.color.set(t.isDark ? '#d0b48a' : '#c4a888')
    rim.intensity = t.isDark ? 26 : 22
  }
  const rim2 = scene.getObjectByName('rim2')
  if (rim2) {
    rim2.color.set(t.isDark ? '#6a9eb0' : '#5a9aa8')
    rim2.intensity = t.isDark ? 18 : 16
  }
  const coreLight = scene.getObjectByName('coreLight')
  if (coreLight) {
    coreLight.color.set(t.isDark ? '#d4b890' : '#6ab0a8')
    coreLight.intensity = t.isDark ? 22 : 20
  }

  // Rebuild dust + structure for theme
  if (dust) {
    scene.remove(dust)
    dust.geometry?.dispose?.()
    dust.material?.dispose?.()
  }
  dust = createDustField()
  scene.add(dust)

  const far = scene.getObjectByName('farStars')
  if (far) {
    scene.remove(far)
    far.geometry?.dispose?.()
    far.material?.dispose?.()
  }
  const farStars = createFarStarfield()
  farStars.name = 'farStars'
  scene.add(farStars)

  buildStructure()
}

function buildStructure() {
  if (!shellGroup || !coreGroup) return
  const t = readTheme()

  // Clear previous structure
  ;[shellGroup, coreGroup].forEach((group) => {
    while (group.children.length) {
      const child = group.children[0]
      child.geometry?.dispose?.()
      if (child.material) {
        if (Array.isArray(child.material)) child.material.forEach((m) => m.dispose?.())
        else child.material.dispose?.()
      }
      group.remove(child)
    }
  })
  pulseMeshes.length = 0

  // --- Soft nested glow shells (teal / mist, not black voids) ---
  const atmospheres = t.isDark
    ? [
        { r: 5.25, color: '#2a4050', opacity: 0.22 },
        { r: 6.5, color: '#1e3040', opacity: 0.14 },
        { r: 8.4, color: '#182838', opacity: 0.1 }
      ]
    : [
        { r: 5.25, color: '#3a6070', opacity: 0.18 },
        { r: 6.5, color: '#2a4a58', opacity: 0.12 },
        { r: 8.4, color: '#1e3848', opacity: 0.08 }
      ]
  atmospheres.forEach((cfg, i) => {
    const mesh = new THREE.Mesh(
      new THREE.SphereGeometry(cfg.r, 40, 40),
      new THREE.MeshBasicMaterial({
        color: cfg.color,
        transparent: true,
        opacity: cfg.opacity,
        side: THREE.BackSide,
        depthWrite: false
      })
    )
    mesh.renderOrder = -10 + i
    shellGroup.add(mesh)
  })

  // --- Translucent glass shell ---
  let glassMaterial
  try {
    glassMaterial = new THREE.MeshPhysicalMaterial({
      color: t.isDark ? '#2a3a48' : '#3a5a68',
      metalness: 0.08,
      roughness: 0.28,
      transmission: 0.45,
      thickness: 0.55,
      transparent: true,
      opacity: 0.28,
      side: THREE.DoubleSide,
      depthWrite: false,
      emissive: new THREE.Color(t.isDark ? '#3a5060' : '#4a7080'),
      emissiveIntensity: 0.12
    })
  } catch {
    glassMaterial = new THREE.MeshPhongMaterial({
      color: '#3a5a68',
      transparent: true,
      opacity: 0.2,
      shininess: 70,
      side: THREE.DoubleSide,
      depthWrite: false
    })
  }
  const glass = new THREE.Mesh(new THREE.SphereGeometry(4.85, 72, 72), glassMaterial)
  glass.renderOrder = -1
  shellGroup.add(glass)

  // --- Wire lattice ---
  const wire = new THREE.Mesh(
    new THREE.SphereGeometry(4.72, 40, 32),
    new THREE.MeshBasicMaterial({
      color: t.isDark ? '#7a9ab0' : '#6a98a8',
      wireframe: true,
      transparent: true,
      opacity: 0.32,
      depthWrite: false
    })
  )
  shellGroup.add(wire)

  // Inner accent lattice
  const wire2 = new THREE.Mesh(
    new THREE.SphereGeometry(4.55, 28, 22),
    new THREE.MeshBasicMaterial({
      color: t.isDark ? '#d0b48a' : '#6a9e98',
      wireframe: true,
      transparent: true,
      opacity: 0.14,
      depthWrite: false
    })
  )
  wire2.rotation.set(0.4, 0.2, 0.15)
  shellGroup.add(wire2)

  // --- Accent orbital rings ---
  const ringMat = new THREE.MeshBasicMaterial({
    color: t.isDark ? '#d0b48a' : '#5f9e96',
    transparent: true,
    opacity: 0.32,
    side: THREE.DoubleSide,
    depthWrite: false
  })
  for (const [rx, ry, rz, scale, op] of [
    [Math.PI / 2, 0, 0, 1, 0.34],
    [Math.PI / 2, 0, Math.PI / 3.2, 1.08, 0.18],
    [Math.PI / 2.5, Math.PI / 5, 0.2, 0.94, 0.24],
    [1.2, 0.6, 0.3, 1.22, 0.12]
  ]) {
    const mat = ringMat.clone()
    mat.opacity = op
    const ring = new THREE.Mesh(
      new THREE.RingGeometry(4.5 * scale, 4.58 * scale, 128),
      mat
    )
    ring.rotation.set(rx, ry, rz)
    ring.renderOrder = 1
    shellGroup.add(ring)
  }

  // --- Meridian arcs ---
  const arcMat = new THREE.LineBasicMaterial({
    color: t.isDark ? '#7a98a8' : '#6a9098',
    transparent: true,
    opacity: 0.28
  })
  for (let i = 0; i < 8; i++) {
    const pts = []
    const yaw = (i / 8) * Math.PI
    for (let j = 0; j <= 56; j++) {
      const t0 = (j / 56) * Math.PI * 2
      pts.push(new THREE.Vector3(
        Math.cos(yaw) * Math.sin(t0) * 4.7,
        Math.cos(t0) * 4.7,
        Math.sin(yaw) * Math.sin(t0) * 4.7
      ))
    }
    shellGroup.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), arcMat))
  }

  // --- Core energy orb ---
  const coreOuter = new THREE.Mesh(
    new THREE.SphereGeometry(1.38, 56, 56),
    new THREE.MeshStandardMaterial({
      color: t.isDark ? '#2a3644' : '#3a5058',
      emissive: t.isDark ? '#c4a574' : '#4a9a90',
      emissiveIntensity: t.isDark ? 0.5 : 0.48,
      metalness: 0.4,
      roughness: 0.28
    })
  )
  coreGroup.add(coreOuter)

  const coreInner = new THREE.Mesh(
    new THREE.SphereGeometry(0.68, 36, 36),
    new THREE.MeshBasicMaterial({
      color: t.isDark ? '#f0dcb0' : '#8ed4cc',
      transparent: true,
      opacity: 0.95
    })
  )
  coreGroup.add(coreInner)
  pulseMeshes.push(coreInner)

  const coreHalo = new THREE.Mesh(
    new THREE.SphereGeometry(2.1, 40, 40),
    new THREE.MeshBasicMaterial({
      color: t.isDark ? '#d0b48a' : '#5ab0a8',
      transparent: true,
      opacity: 0.16,
      depthWrite: false,
      side: THREE.BackSide
    })
  )
  coreGroup.add(coreHalo)
  pulseMeshes.push(coreHalo)

  const coreHalo2 = new THREE.Mesh(
    new THREE.SphereGeometry(2.85, 36, 36),
    new THREE.MeshBasicMaterial({
      color: t.isDark ? '#a88858' : '#3a8a82',
      transparent: true,
      opacity: 0.08,
      depthWrite: false,
      side: THREE.BackSide
    })
  )
  coreGroup.add(coreHalo2)
  pulseMeshes.push(coreHalo2)

  // Orbiting micro particles
  const orbitGeo = new THREE.BufferGeometry()
  const orbitPos = []
  for (let i = 0; i < 72; i++) {
    const a = (i / 72) * Math.PI * 2
    const r = 1.9 + (i % 4) * 0.12
    orbitPos.push(Math.cos(a) * r, Math.sin(a * 2.1) * 0.42, Math.sin(a) * r)
  }
  orbitGeo.setAttribute('position', new THREE.Float32BufferAttribute(orbitPos, 3))
  const orbit = new THREE.Points(
    orbitGeo,
    new THREE.PointsMaterial({
      color: t.isDark ? '#e8d4a8' : '#8ed4cc',
      size: 0.05,
      transparent: true,
      opacity: 0.9,
      depthWrite: false,
      sizeAttenuation: true
    })
  )
  orbit.name = 'coreOrbit'
  coreGroup.add(orbit)
}

function createDustField() {
  const t = readTheme()
  const count = 900
  const geometry = new THREE.BufferGeometry()
  const positions = new Float32Array(count * 3)
  const colors = new Float32Array(count * 3)
  const brand = t.brand.split(',').map((n) => Number(n.trim()) / 255)
  const accent = t.accent.split(',').map((n) => Number(n.trim()) / 255)
  for (let i = 0; i < count; i++) {
    const i3 = i * 3
    const radius = 6 + Math.pow(Math.random(), 0.55) * 55
    const u = Math.random()
    const v = Math.random()
    const theta = 2 * Math.PI * u
    const phi = Math.acos(2 * v - 1)
    positions[i3] = radius * Math.sin(phi) * Math.cos(theta)
    positions[i3 + 1] = radius * Math.sin(phi) * Math.sin(theta) * 0.72
    positions[i3 + 2] = radius * Math.cos(phi)
    const useBrand = i % 3 !== 0
    const c = useBrand ? brand : accent
    const shade = 0.35 + Math.random() * 0.65
    colors[i3] = c[0] * shade
    colors[i3 + 1] = c[1] * shade
    colors[i3 + 2] = c[2] * shade
  }
  geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3))
  geometry.setAttribute('color', new THREE.BufferAttribute(colors, 3))
  return new THREE.Points(
    geometry,
    new THREE.PointsMaterial({
      size: 0.06,
      vertexColors: true,
      transparent: true,
      opacity: 0.78,
      depthWrite: false,
      sizeAttenuation: true,
      blending: THREE.AdditiveBlending
    })
  )
}

function createFarStarfield() {
  const count = 1200
  const geometry = new THREE.BufferGeometry()
  const positions = new Float32Array(count * 3)
  for (let i = 0; i < count; i++) {
    const i3 = i * 3
    const radius = 70 + Math.random() * 90
    const u = Math.random()
    const v = Math.random()
    const theta = 2 * Math.PI * u
    const phi = Math.acos(2 * v - 1)
    positions[i3] = radius * Math.sin(phi) * Math.cos(theta)
    positions[i3 + 1] = radius * Math.sin(phi) * Math.sin(theta)
    positions[i3 + 2] = radius * Math.cos(phi)
  }
  geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3))
  return new THREE.Points(
    geometry,
    new THREE.PointsMaterial({
      color: '#e0eaf0',
      size: 0.14,
      transparent: true,
      opacity: 0.62,
      depthWrite: false,
      sizeAttenuation: true,
      blending: THREE.AdditiveBlending
    })
  )
}

function clearGenerated() {
  for (const mesh of nodeMeshes.values()) {
    mesh.geometry?.dispose()
    disposeMaterial(mesh.material)
    mesh.traverse((c) => {
      if (c !== mesh) {
        c.geometry?.dispose?.()
        if (c.material) disposeMaterial(c.material)
      }
    })
    graphGroup.remove(mesh)
  }
  nodeMeshes.clear()

  for (const sprite of labelSprites.values()) {
    sprite.material?.map?.dispose?.()
    disposeMaterial(sprite.material)
    graphGroup.remove(sprite)
  }
  labelSprites.clear()

  const removable = graphGroup.children.filter((child) => child.userData?.generated)
  removable.forEach((child) => {
    child.geometry?.dispose?.()
    if (child.material) {
      if (Array.isArray(child.material)) child.material.forEach((m) => disposeMaterial(m))
      else disposeMaterial(child.material)
    }
    graphGroup.remove(child)
  })
}

function buildGraph() {
  if (!graphGroup) return
  clearGenerated()

  const t = readTheme()
  const nodeMap = new Map()
  props.nodes.forEach((node) => nodeMap.set(node.id, node))

  props.nodes.forEach((node, index) => {
    const mesh = createNodeMesh(node, index, props.nodes.length)
    nodeMeshes.set(node.id, mesh)
    graphGroup.add(mesh)
    if (shouldShowLabel(node)) {
      const sprite = createLabelSprite(node, mesh.position)
      labelSprites.set(node.id, sprite)
      graphGroup.add(sprite)
    }
  })

  props.links.forEach((link, linkIndex) => {
    const sourceMesh = nodeMeshes.get(link.source)
    const targetMesh = nodeMeshes.get(link.target)
    if (!sourceMesh || !targetMesh) return
    const curve = createLinkCurve(sourceMesh.position, targetMesh.position, linkIndex)
    const points = curve.getPoints(28)
    const geometry = new THREE.BufferGeometry().setFromPoints(points)
    const color = link.color || '#6a8a9a'
    const line = new THREE.Line(
      geometry,
      new THREE.LineBasicMaterial({
        color,
        transparent: true,
        opacity: 0.4,
        depthWrite: false
      })
    )
    line.userData.generated = true
    graphGroup.add(line)

    // Subtle glow twin for stronger links
    if (linkIndex % 3 === 0) {
      const glow = new THREE.Line(
        geometry.clone(),
        new THREE.LineBasicMaterial({
          color,
          transparent: true,
          opacity: 0.12,
          depthWrite: false
        })
      )
      glow.userData.generated = true
      graphGroup.add(glow)
    }
  })

  highlightActiveNode()
}

function createLinkCurve(a, b, seed) {
  const mid = a.clone().add(b).multiplyScalar(0.5)
  const dir = b.clone().sub(a)
  const len = dir.length() || 1
  // Lift midpoint slightly outward from center for arc
  const outward = mid.clone().normalize().multiplyScalar(0.35 + (seed % 5) * 0.05)
  // Slight perpendicular wobble
  const perp = new THREE.Vector3(-dir.z, 0, dir.x).normalize().multiplyScalar(((seed % 7) - 3) * 0.08)
  mid.add(outward).add(perp)
  // Keep mid not too far
  if (mid.length() > 5.2) mid.setLength(5.2)
  if (mid.length() < 0.8 && len > 1) mid.setLength(1.2)
  return new THREE.QuadraticBezierCurve3(a.clone(), mid, b.clone())
}

function createNodeMesh(node, index, total) {
  const baseRadius = node.type === 'root' ? 0.38 : node.type === 'chapter' ? 0.26 : node.type === 'practice' ? 0.2 : 0.17
  const strength = Number(node.strength || 0.5)
  const radius = baseRadius * (0.92 + strength * 0.4)
  const nodeColor = getNodeColor(node.type)
  const statusColor = getStatusColor(node.status)
  const baseIntensity = node.type === 'root' ? 0.62 : 0.22 + strength * 0.42

  const geometry = new THREE.SphereGeometry(radius, 28, 28)
  const material = new THREE.MeshStandardMaterial({
    color: nodeColor,
    emissive: new THREE.Color(statusColor),
    emissiveIntensity: baseIntensity,
    metalness: node.type === 'root' ? 0.5 : 0.28,
    roughness: node.type === 'root' ? 0.24 : 0.38
  })
  const mesh = new THREE.Mesh(geometry, material)
  const position = node.position || fibonacciPosition(index, Math.max(total, 1), node.type === 'root' ? 0 : 4.55)
  mesh.position.set(position.x, position.y, position.z)
  mesh.userData = {
    node,
    baseIntensity,
    baseScale: 1,
    targetScale: 1,
    pulsePhase: Math.random() * Math.PI * 2
  }

  if (node.type !== 'root') {
    const halo = new THREE.Mesh(
      new THREE.SphereGeometry(radius * 1.75, 20, 20),
      new THREE.MeshBasicMaterial({
        color: statusColor,
        transparent: true,
        opacity: 0.14 + strength * 0.12,
        depthWrite: false,
        blending: THREE.AdditiveBlending
      })
    )
    halo.userData.generated = true
    mesh.add(halo)

    if (node.type === 'chapter' || node.type === 'path') {
      const ring = new THREE.Mesh(
        new THREE.TorusGeometry(radius * 1.4, 0.016, 8, 48),
        new THREE.MeshBasicMaterial({
          color: nodeColor,
          transparent: true,
          opacity: 0.65,
          depthWrite: false
        })
      )
      ring.rotation.x = Math.PI / 2.4
      ring.userData.generated = true
      mesh.add(ring)
    }
  } else {
    const halo = new THREE.Mesh(
      new THREE.SphereGeometry(radius * 1.9, 24, 24),
      new THREE.MeshBasicMaterial({
        color: '#c4a574',
        transparent: true,
        opacity: 0.18,
        depthWrite: false,
        side: THREE.BackSide,
        blending: THREE.AdditiveBlending
      })
    )
    mesh.add(halo)
  }

  return mesh
}

function shouldShowLabel(node) {
  return ['root', 'chapter', 'topic', 'practice', 'path'].includes(node.type)
}

function createLabelSprite(node, position) {
  const canvas = document.createElement('canvas')
  canvas.width = 640
  canvas.height = 144
  const ctx = canvas.getContext('2d')
  if (!ctx) {
    const fallback = new THREE.Sprite(new THREE.SpriteMaterial({ color: '#ffffff' }))
    fallback.position.set(position.x, position.y + 0.42, position.z)
    return fallback
  }

  const statusColor = getStatusColor(node.status)
  const bg = 'rgba(24, 42, 50, 0.9)'
  const border = 'rgba(255, 255, 255, 0.2)'
  const text = '#f7f4ef'

  ctx.clearRect(0, 0, canvas.width, canvas.height)
  ctx.save()
  ctx.shadowColor = 'rgba(0,0,0,0.65)'
  ctx.shadowBlur = 18
  ctx.shadowOffsetY = 4
  roundRect(ctx, 12, 22, 616, 100, 34, bg, border)
  ctx.restore()
  roundRect(ctx, 12, 22, 616, 100, 34, bg, border)

  ctx.fillStyle = statusColor
  ctx.beginPath()
  ctx.arc(48, 72, 12, 0, Math.PI * 2)
  ctx.fill()
  ctx.strokeStyle = 'rgba(255,255,255,0.35)'
  ctx.lineWidth = 2
  ctx.beginPath()
  ctx.arc(48, 72, 12, 0, Math.PI * 2)
  ctx.stroke()

  const label = String(node.label || '').slice(0, 22)
  ctx.font = '700 34px "Microsoft YaHei", "PingFang SC", "Segoe UI", sans-serif'
  ctx.textBaseline = 'middle'
  ctx.lineWidth = 4
  ctx.strokeStyle = 'rgba(0,0,0,0.4)'
  ctx.strokeText(label, 72, 72)
  ctx.fillStyle = text
  ctx.fillText(label, 72, 72)

  const texture = new THREE.CanvasTexture(canvas)
  texture.needsUpdate = true
  if (THREE.SRGBColorSpace && 'colorSpace' in texture) {
    texture.colorSpace = THREE.SRGBColorSpace
  }
  const material = new THREE.SpriteMaterial({
    map: texture,
    transparent: true,
    depthWrite: false,
    depthTest: false
  })
  const sprite = new THREE.Sprite(material)
  const strength = Number(node.strength || 0.5)
  sprite.scale.set(2.75 + strength * 0.7, 0.7 + strength * 0.16, 1)
  sprite.position.set(position.x, position.y + 0.58 + strength * 0.2, position.z)
  sprite.renderOrder = 12
  sprite.userData = { nodeId: node.id, baseScaleX: sprite.scale.x, baseScaleY: sprite.scale.y }
  return sprite
}

function roundRect(ctx, x, y, width, height, radius, fill, stroke) {
  ctx.beginPath()
  ctx.moveTo(x + radius, y)
  ctx.lineTo(x + width - radius, y)
  ctx.quadraticCurveTo(x + width, y, x + width, y + radius)
  ctx.lineTo(x + width, y + height - radius)
  ctx.quadraticCurveTo(x + width, y + height, x + width - radius, y + height)
  ctx.lineTo(x + radius, y + height)
  ctx.quadraticCurveTo(x, y + height, x, y + height - radius)
  ctx.lineTo(x, y + radius)
  ctx.quadraticCurveTo(x, y, x + radius, y)
  ctx.closePath()
  ctx.fillStyle = fill
  ctx.fill()
  ctx.strokeStyle = stroke
  ctx.lineWidth = 2
  ctx.stroke()
}

function fibonacciPosition(index, total, radius) {
  if (radius === 0) return { x: 0, y: 0, z: 0 }
  const n = Math.max(total, 1)
  const offset = 2 / n
  const increment = Math.PI * (3 - Math.sqrt(5))
  const y = ((index * offset) - 1) + (offset / 2)
  const r = Math.sqrt(Math.max(0, 1 - y * y))
  const phi = index * increment
  return {
    x: Math.cos(phi) * r * radius,
    y: y * radius,
    z: Math.sin(phi) * r * radius
  }
}

function getNodeColor(type) {
  // Soft pastel-tech on teal mist
  const palette = {
    root: '#f0ebe4',
    chapter: '#7eb4d4',
    topic: '#7ec8a0',
    practice: '#dcc08a',
    path: '#a8b0e0'
  }
  return palette[type] || '#b0b8c0'
}

function getStatusColor(status) {
  const palette = {
    unstarted: '#8a8680',
    weak: '#b39268',
    building: '#6b8fad',
    strong: '#6a9a78'
  }
  return palette[status] || '#9a958c'
}

function highlightActiveNode() {
  nodeMeshes.forEach((mesh, id) => {
    const { baseIntensity } = mesh.userData
    const isActive = props.activeNodeId && props.activeNodeId === id
    const isHover = hoveredId === id
    mesh.userData.targetScale = isActive ? 1.38 : isHover ? 1.18 : 1
    if (mesh.material?.emissiveIntensity != null) {
      mesh.material.emissiveIntensity = isActive
        ? Math.max(0.85, baseIntensity + 0.32)
        : isHover
          ? baseIntensity + 0.16
          : baseIntensity
    }
  })
  labelSprites.forEach((sprite, id) => {
    const isActive = props.activeNodeId && props.activeNodeId === id
    const isHover = hoveredId === id
    const baseX = sprite.userData?.baseScaleX || 2.4
    const baseY = sprite.userData?.baseScaleY || 0.7
    const k = isActive ? 1.12 : isHover ? 1.06 : 1
    sprite.scale.set(baseX * k, baseY * k, 1)
  })
}

function pickNode(event) {
  const host = canvasHost.value
  if (!host || !camera) return null
  const rect = host.getBoundingClientRect()
  pointer.x = ((event.clientX - rect.left) / rect.width) * 2 - 1
  pointer.y = -((event.clientY - rect.top) / rect.height) * 2 + 1
  raycaster.setFromCamera(pointer, camera)
  const hits = raycaster.intersectObjects([...nodeMeshes.values()], false)
  return hits[0]?.object || null
}

function onPointerMove(event) {
  const host = canvasHost.value
  const mesh = pickNode(event)
  const nextId = mesh?.userData?.node?.id || ''
  if (nextId !== hoveredId) {
    hoveredId = nextId
    highlightActiveNode()
  }
  if (host) host.style.cursor = nextId ? 'pointer' : 'grab'
  // Pause auto-rotate while hovering a node for focus
  if (controls) controls.autoRotate = !nextId
}

function onPointerDown(event) {
  pointerDown = { x: event.clientX, y: event.clientY, t: Date.now() }
}

function onPointerUp(event) {
  if (!pointerDown) return
  const dx = event.clientX - pointerDown.x
  const dy = event.clientY - pointerDown.y
  const dist = Math.hypot(dx, dy)
  pointerDown = null
  if (dist > 6) return
  const mesh = pickNode(event)
  const node = mesh?.userData?.node
  if (node) emit('select', node)
}

function handleResize() {
  const host = canvasHost.value
  if (!host || !renderer || !camera) return
  const width = host.clientWidth || 900
  const height = host.clientHeight || 620
  camera.aspect = width / height
  camera.updateProjectionMatrix()
  renderer.setSize(width, height)
}

function animate() {
  animationFrame = requestAnimationFrame(animate)
  const elapsed = clock ? clock.getElapsedTime() : 0

  // Gentle structure drift
  if (shellGroup) {
    shellGroup.rotation.y = elapsed * 0.03
    shellGroup.rotation.x = Math.sin(elapsed * 0.12) * 0.03
  }
  if (coreGroup) {
    coreGroup.rotation.y = -elapsed * 0.08
    const orbit = coreGroup.getObjectByName('coreOrbit')
    if (orbit) orbit.rotation.y = elapsed * 0.35
  }
  pulseMeshes.forEach((mesh, i) => {
    if (!mesh) return
    const s = 1 + Math.sin(elapsed * 1.4 + i) * (0.04 + i * 0.02)
    mesh.scale.setScalar(s)
    if (mesh.material && mesh.material.opacity != null && i === 1) {
      mesh.material.opacity = 0.07 + Math.sin(elapsed * 1.2) * 0.025
    }
  })

  // Node idle pulse + smooth scale toward hover/active target
  nodeMeshes.forEach((mesh) => {
    const data = mesh.userData
    if (!data) return
    const pulse = 1 + Math.sin(elapsed * 1.6 + data.pulsePhase) * 0.025
    const target = (data.targetScale || 1) * pulse
    const current = mesh.scale.x
    const next = current + (target - current) * 0.12
    mesh.scale.setScalar(next)
  })

  if (dust) {
    dust.rotation.y += 0.00035
    dust.rotation.x += 0.00012
  }
  const farStars = scene?.getObjectByName('farStars')
  if (farStars) {
    farStars.rotation.y += 0.00008
  }

  if (graphGroup && !hoveredId) {
    graphGroup.position.y = Math.sin(elapsed * 0.45) * 0.035
  }

  // Soft exposure breathing
  if (renderer && 'toneMappingExposure' in renderer) {
    renderer.toneMappingExposure = 1.1 + Math.sin(elapsed * 0.35) * 0.04
  }

  controls?.update()
  renderer?.render(scene, camera)
}
</script>

<style scoped>
.sphere-shell {
  position: relative;
  min-height: 680px;
  overflow: hidden;
  border: 0.5px solid rgba(var(--brand-rgb), 0.18);
  border-radius: var(--radius-xl, 18px);
  /* Soft teal mist well — airy cosmic, not pure black */
  background:
    radial-gradient(ellipse 90% 80% at 50% 45%, #2a4550 0%, #1a303c 48%, #142830 100%);
  box-shadow:
    inset 0 0 60px rgba(20, 40, 48, 0.35),
    inset 0 1px 0 rgba(255, 255, 255, 0.1),
    var(--shadow-md);
}

.sphere-shell::after {
  content: '';
  position: absolute;
  inset: 0;
  pointer-events: none;
  z-index: 1;
  border-radius: inherit;
  /* Light vignette only */
  background:
    radial-gradient(ellipse 80% 75% at 50% 48%, transparent 42%, rgba(10, 24, 32, 0.28) 100%),
    linear-gradient(180deg, rgba(255, 255, 255, 0.04) 0%, transparent 22%, transparent 78%, rgba(8, 20, 28, 0.22) 100%);
}

.sphere-shell.is-ready .sphere-canvas {
  animation: sphere-fade-in 700ms cubic-bezier(0.16, 1, 0.3, 1) both;
}

@keyframes sphere-fade-in {
  from { opacity: 0; filter: blur(6px); }
  to { opacity: 1; filter: none; }
}

.sphere-canvas {
  width: 100%;
  height: 680px;
  position: relative;
  z-index: 0;
}

.sphere-canvas :deep(canvas) {
  display: block;
  width: 100% !important;
  height: 100% !important;
  cursor: grab;
}

.sphere-canvas :deep(canvas:active) {
  cursor: grabbing;
}

.sphere-overlay {
  position: absolute;
  left: 22px;
  right: 22px;
  display: flex;
  justify-content: space-between;
  gap: 16px;
  pointer-events: none;
  z-index: 2;
}

.sphere-overlay.top {
  top: 20px;
  align-items: flex-start;
}

.title-block {
  max-width: min(420px, 70%);
  padding: 12px 16px;
  border-radius: 16px;
  background: rgba(28, 48, 56, 0.72);
  border: 0.5px solid rgba(255, 255, 255, 0.16);
  box-shadow: 0 8px 24px rgba(12, 28, 36, 0.28);
  backdrop-filter: blur(14px) saturate(150%);
  -webkit-backdrop-filter: blur(14px) saturate(150%);
}

.sphere-overlay.top strong {
  display: block;
  color: #f7f4ef;
  font-size: 1.12rem;
  font-weight: 700;
  letter-spacing: -0.02em;
}

.sphere-overlay.top p {
  margin: 6px 0 0;
  color: rgba(240, 236, 228, 0.78);
  font-size: 0.86rem;
  line-height: 1.55;
}

.sphere-overlay.bottom {
  bottom: 16px;
  align-items: flex-end;
}

.legend-block {
  display: grid;
  gap: 8px;
}

.legend {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  font-size: 0.78rem;
  font-weight: 600;
}

.legend span {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 7px 11px;
  background: rgba(32, 52, 60, 0.7);
  border: 0.5px solid rgba(255, 255, 255, 0.14);
  border-radius: 999px;
  box-shadow: 0 6px 16px rgba(12, 28, 36, 0.22);
  color: #f4f0ea;
  backdrop-filter: blur(12px) saturate(150%);
  -webkit-backdrop-filter: blur(12px) saturate(150%);
}

.status-legend span {
  background: rgba(28, 48, 56, 0.66);
}

.legend i {
  display: inline-block;
  width: 9px;
  height: 9px;
  border-radius: 50%;
  box-shadow: 0 0 0 2px rgba(var(--brand-rgb), 0.1);
}

.hint {
  max-width: min(260px, 42vw);
  padding: 10px 14px;
  color: #f4f0ea;
  font-size: 0.78rem;
  font-weight: 600;
  line-height: 1.45;
  background: rgba(32, 52, 60, 0.7);
  border: 0.5px solid rgba(255, 255, 255, 0.14);
  border-radius: 14px;
  box-shadow: 0 6px 16px rgba(12, 28, 36, 0.22);
  backdrop-filter: blur(12px) saturate(150%);
  -webkit-backdrop-filter: blur(12px) saturate(150%);
}

@media (max-width: 760px) {
  .sphere-shell,
  .sphere-canvas {
    min-height: 540px;
    height: 540px;
  }

  .sphere-overlay {
    left: 12px;
    right: 12px;
    flex-direction: column;
  }

  .title-block {
    max-width: 100%;
  }

  .hint {
    max-width: 100%;
  }
}
</style>
