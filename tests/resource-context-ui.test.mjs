import assert from 'node:assert/strict'
import fs from 'node:fs'
import test from 'node:test'

const apiSource = fs.readFileSync(new URL('../frontend/src/api.js', import.meta.url), 'utf8')
const hubSource = fs.readFileSync(new URL('../frontend/src/views/ResourceHub.vue', import.meta.url), 'utf8')
const drawerSource = fs.readFileSync(new URL('../frontend/src/components/resources/ResourceGenerateDrawer.vue', import.meta.url), 'utf8')
const cardSource = fs.readFileSync(new URL('../frontend/src/components/resources/ResourceCard.vue', import.meta.url), 'utf8')
const learningContextSource = fs.readFileSync(new URL('../frontend/src/utils/learningContext.js', import.meta.url), 'utf8')
const homeSource = fs.readFileSync(new URL('../frontend/src/views/Home.vue', import.meta.url), 'utf8')
const learningSource = fs.readFileSync(new URL('../frontend/src/views/LearningPlanView.vue', import.meta.url), 'utf8')

test('resource generation client loads the user-scoped learning context', () => {
  assert.match(apiSource, /getResourceContext/)
  assert.match(hubSource, /loadResourceContext/)
  assert.match(hubSource, /question_bank_scope/)
  assert.match(apiSource, /generateResource:\s*\(data\) => api\.post\('\/resources\/generate', data, withSilentError\(\{ timeout: 300000 \}\)\)/)
})

test('resource drawer exposes official and custom question-bank scope', () => {
  assert.match(drawerSource, /资源依据/)
  assert.match(drawerSource, /question_bank_scope/)
  assert.match(drawerSource, /questionBankOptions/)
})

test('resource generator keeps only editable controls instead of repeating learning context', () => {
  assert.doesNotMatch(drawerSource, /class="generation-context"/)
  assert.doesNotMatch(drawerSource, /const contextTokens = computed/)
  assert.doesNotMatch(drawerSource, /当前科目.*学习阶段.*薄弱知识点/s)
  assert.match(drawerSource, /资源类型/)
  assert.match(drawerSource, /资源依据/)
  assert.match(drawerSource, /预计学习时长/)
})

test('resource cards retain the generated path, knowledge points, reason and learning progress', () => {
  for (const field of ['source_path', 'related_knowledge_points', 'generation_reason', 'progress_percent']) {
    assert.match(cardSource, new RegExp(field))
  }
  assert.match(cardSource, /<el-progress/)
  assert.match(cardSource, /关联知识/)
  assert.match(cardSource, /生成依据/)
})

test('resource drawer keeps the requested learning duration in generation payloads', () => {
  assert.match(drawerSource, /预计学习时长/)
  assert.match(drawerSource, /expected_minutes/)
  assert.match(hubSource, /expected_minutes: payload\.expected_minutes/)
})

test('resource generation refreshes the visible learning evidence after saving', () => {
  assert.match(hubSource, /await Promise\.all\(\[loadResources\(\), loadResourceContext\(\)\]\)/)
  assert.match(hubSource, /ElMessage\.success\(`\$\{generated\?\.title \|\| typeMeta\(payload\.resource_type\)\.label\}已生成！`\)/)
})

test('resource generation shows the server error instead of a generic failure toast', () => {
  const generateHandler = hubSource.match(/async function onGenerateSubmit\(payload\) \{[\s\S]*?\n\}\n\n<\/script>/)?.[0] || ''
  assert.match(generateHandler, /catch \(error\)/)
  assert.match(generateHandler, /error\?\.response\?\.data\?\.detail/)
})

test('generated resource types are shown directly instead of hiding in a collapsed related group', () => {
  assert.match(hubSource, /const collapsedGroups = ref\(new Set\(\['done'\]\)\)/)
  assert.match(hubSource, /const useGroupedView = computed\(\(\) => false\)/)
  const generateHandler = hubSource.match(/async function onGenerateSubmit\(payload\) \{[\s\S]*?\n\}\n\n<\/script>/)?.[0] || ''
  assert.match(generateHandler, /const generated = await api\.generateResource/)
  assert.match(generateHandler, /filterType\.value = payload\.resource_type/)
})

test('resource type counters use a stable unfiltered overview rather than the selected result list', () => {
  assert.match(hubSource, /const overviewResources = ref\(\[\]\)/)
  assert.match(hubSource, /count: overviewResources\.value\.filter/)
  assert.match(hubSource, /label: '全部', count: overviewResources\.value\.length/)
  assert.match(hubSource, /const \[data, overview\] = await Promise\.all/)
})

test('the all-resources tab uses a flat list instead of hiding cards in stage groups', () => {
  assert.match(hubSource, /const useGroupedView = computed\(\(\) => false\)/)
  assert.match(hubSource, /全部资源/)
})

test('related-resource generation remains available from a prepared learning stage', () => {
  assert.match(learningContextSource, /openGenerator = false/)
  assert.match(learningContextSource, /open_generator: openGenerator \? '1' : '0'/)
  assert.match(hubSource, /route\.query\.open_generator === '1'/)
  assert.match(hubSource, /生成相关资源/)
})

test('the learning page keeps the prefilled related-resource generator', () => {
  assert.match(learningSource, /生成相关资源/)
  assert.match(learningSource, /openGenerator: true/)
  assert.match(learningSource, /buildResourceRoute/)
})

test('today page replaces duplicated navigation shortcuts with actionable daily tasks', () => {
  assert.match(homeSource, /今日待办/)
  assert.match(homeSource, /const todayTodoItems = computed/)
  assert.match(homeSource, /去题库练习/)
  assert.doesNotMatch(homeSource, /接下来还可以/)
  assert.doesNotMatch(homeSource, /问 AI 辅导/)
  assert.doesNotMatch(homeSource, /生成相关资源/)
  assert.doesNotMatch(homeSource, /goTutor/)
  assert.doesNotMatch(homeSource, /openRelatedResourceGenerator/)
  assert.doesNotMatch(homeSource, /goLearningPlanStage/)
})

test('PPT download has an API path that reports download failures', () => {
  const detailSource = fs.readFileSync(new URL('../frontend/src/components/resources/ResourceDetailDialog.vue', import.meta.url), 'utf8')
  assert.match(apiSource, /downloadPresentation\s*:/)
  assert.match(apiSource, /permanentlyDeleteResource\s*:/)
  assert.match(detailSource, /await api\.downloadPresentation/)
})

test('animation resources normalize escaped payloads and expose step controls', () => {
  const detailSource = fs.readFileSync(new URL('../frontend/src/components/resources/ResourceDetailDialog.vue', import.meta.url), 'utf8')
  assert.match(detailSource, /normalizeAnimationContent/)
  assert.match(detailSource, /String\.fromCharCode/)
  assert.match(detailSource, /animationSteps/)
  assert.match(detailSource, /动画演示方案/)
  assert.match(detailSource, /上一步/)
  assert.match(detailSource, /下一步/)
})

test('mind maps validate Mermaid input and fall back to a readable outline', () => {
  const detailSource = fs.readFileSync(new URL('../frontend/src/components/resources/ResourceDetailDialog.vue', import.meta.url), 'utf8')
  assert.match(detailSource, /mermaid\.parse\(code, \{ suppressErrors: true \}\)/)
  assert.match(detailSource, /buildMindMapOutline/)
  assert.match(detailSource, /mindMapOutline/)
  assert.match(detailSource, /normalizeMindMapContent/)
})

test('resource details retain source learning actions without duplicating card buttons', () => {
  const detailSource = fs.readFileSync(new URL('../frontend/src/components/resources/ResourceDetailDialog.vue', import.meta.url), 'utf8')
  for (const label of ['收藏', '加入复盘', '查看引用来源', '复制代码', '查看运行说明', '查看关联知识', '查看知识详解', '查看知识探索树', '查看知识图谱']) {
    assert.match(detailSource, new RegExp(label))
  }
  assert.match(detailSource, /interaction_state/)
  assert.match(detailSource, /is_favorited/)
})

test('resource details avoid repeating tab information in a top summary panel', () => {
  const detailSource = fs.readFileSync(new URL('../frontend/src/components/resources/ResourceDetailDialog.vue', import.meta.url), 'utf8')
  assert.doesNotMatch(detailSource, /class="production-panel"/)
  assert.doesNotMatch(detailSource, /const detailSuggestion = computed/)
})

test('resource details render generation records through one visualizer only', () => {
  const detailSource = fs.readFileSync(new URL('../frontend/src/components/resources/ResourceDetailDialog.vue', import.meta.url), 'utf8')
  assert.match(detailSource, /<WorkflowVisualizer/)
  assert.doesNotMatch(detailSource, /class="workflow-list"/)
  assert.doesNotMatch(detailSource, /v-for="\(log, index\) in workflowLogs"/)
})
