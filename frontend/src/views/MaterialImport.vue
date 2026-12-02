<template>
  <div class="page-stack tools-page">
    <!-- A. Hero -->
    <section class="section-card tools-hero">
      <div class="hero-main">
        <div class="hero-copy">
          <div class="hero-title-row">
            <h2>上传</h2>
            <span class="status-pill info">资料 · 题库</span>
          </div>
          <p class="hero-summary">
            导入课程讲义与题目，检索知识片段，再继续生成讲解、做练习或去辅导追问。
          </p>
        </div>
        <div class="hero-actions">
          <button type="button" class="btn-secondary" @click="router.push('/resources')">资源中心</button>
          <button type="button" class="btn-text" @click="router.push('/knowledge-graph')">图谱</button>
          <button type="button" class="btn-text" @click="router.push('/tutor')">辅导</button>
          <button type="button" class="btn-text" @click="router.push('/practice-center')">练习</button>
        </div>
      </div>
      <MetricStrip :items="summaryMetrics" />
    </section>

    <!-- B. Primary workspace tabs -->
    <section class="section-card workspace-nav">
      <div class="workspace-tabs" role="tablist" aria-label="上传分区">
        <button
          v-for="tab in primaryTabs"
          :key="tab.value"
          type="button"
          role="tab"
          class="workspace-tab"
          :class="{ active: activeTab === tab.value }"
          :aria-selected="activeTab === tab.value"
          @click="activeTab = tab.value"
        >
          <strong>{{ tab.label }}</strong>
          <span>{{ tab.hint }}</span>
        </button>
      </div>
    </section>

    <!-- C1. Course materials -->
    <template v-if="activeTab === 'material'">
      <section class="material-layout">
        <section class="section-card form-panel">
          <header class="block-head">
            <div>
              <h3>导入课程资料</h3>
              <p class="sub">支持 Markdown、TXT、PDF。自动识别章节并切分为可搜索片段。</p>
            </div>
          </header>
          <el-form label-position="top" class="import-form">
            <el-form-item label="课程科目 *">
              <el-select v-model="materialForm.subject" filterable allow-create placeholder="例如：人工智能导论" class="field-full">
                <el-option v-for="s in allSubjects" :key="s" :label="s" :value="s" />
              </el-select>
            </el-form-item>
            <el-form-item label="资料标题">
              <el-input v-model="materialForm.title" placeholder="不填则使用文件名" />
            </el-form-item>
            <el-form-item label="来源链接 / 资料出处">
              <el-input v-model="materialForm.sourceUrl" placeholder="可选，用于文档说明和引用追溯" />
            </el-form-item>
            <el-upload
              ref="materialUpload"
              drag
              :auto-upload="false"
              :limit="1"
              accept=".md,.markdown,.txt,.pdf"
              :on-change="handleMaterialFileChange"
              :on-remove="() => { materialFile = null }"
            >
              <el-icon :size="40" color="var(--ink-faint)"><UploadFilled /></el-icon>
              <div class="upload-text">
                <p>拖入课程资料，或 <em>点击选择文件</em></p>
                <p class="upload-hint">讲义、章节笔记或教材摘要</p>
              </div>
            </el-upload>
            <div class="action-row">
              <button
                type="button"
                class="btn-primary"
                :disabled="!materialFile || !materialForm.subject || materialImporting"
                @click="doMaterialImport"
              >
                {{ materialImporting ? '导入中…' : '导入知识库' }}
              </button>
              <button type="button" class="btn-text" :disabled="loadingMaterials" @click="loadMaterials">
                刷新列表
              </button>
            </div>
          </el-form>
        </section>

        <section class="section-card list-panel">
          <header class="block-head">
            <div>
              <h3>已导入资料</h3>
              <p class="sub">{{ materials.length }} 份课程资料</p>
            </div>
          </header>
          <el-empty v-if="materials.length === 0 && !loadingMaterials" description="暂无课程资料" :image-size="64" />
          <div v-else class="material-list" v-loading="loadingMaterials">
            <article v-for="item in materials" :key="item.id" class="material-card">
              <div class="material-title">
                <strong>{{ item.title }}</strong>
                <el-tag size="small" type="info" effect="plain">{{ item.source_type }}</el-tag>
              </div>
              <div class="material-meta">
                <span>{{ item.subject }}</span>
                <span>{{ item.chunk_count }} 个知识片段</span>
                <span>{{ formatTime(item.created_at) }}</span>
              </div>
              <div class="tag-wrap">
                <el-tag
                  v-for="point in (item.knowledge_points || []).slice(0, 8)"
                  :key="point"
                  size="small"
                  effect="plain"
                >
                  {{ point }}
                </el-tag>
              </div>
              <div class="material-actions">
                <button type="button" class="btn-secondary" @click="showMaterialDetail(item)">查看片段</button>
                <button type="button" class="btn-text" @click="openTutorWithMaterial(item)">去辅导</button>
                <button type="button" class="btn-text danger" @click="removeMaterial(item)">删除</button>
              </div>
            </article>
          </div>
        </section>
      </section>

      <section class="section-card search-panel">
        <header class="block-head">
          <div>
            <h3>知识库检索</h3>
            <p class="sub">搜索已导入片段，再去辅导讲解或生成配套资源</p>
          </div>
        </header>
        <div class="search-bar">
          <el-select v-model="knowledgeSearch.subject" placeholder="科目（可选）" clearable>
            <el-option v-for="s in allSubjects" :key="s" :label="s" :value="s" />
          </el-select>
          <el-input
            v-model="knowledgeSearch.query"
            placeholder="例如：递归终止条件、Huffman 编码"
            clearable
            @keyup.enter="runKnowledgeSearch"
          />
          <button
            type="button"
            class="btn-primary"
            :disabled="!knowledgeSearch.query.trim() || searchingKnowledge"
            @click="runKnowledgeSearch"
          >
            {{ searchingKnowledge ? '检索中…' : '检索' }}
          </button>
        </div>

        <div v-if="knowledgeResults.length" class="knowledge-result-list">
          <article v-for="item in knowledgeResults" :key="item.chunk_id" class="knowledge-result-card">
            <div class="knowledge-result-head">
              <div>
                <strong>{{ item.title }}</strong>
                <p>{{ item.subject }} · {{ item.chapter || '未分章' }}</p>
              </div>
              <div class="result-actions">
                <button type="button" class="btn-secondary" @click="openTutorWithChunk(item)">去辅导</button>
                <button type="button" class="btn-text" @click="openResourceWithChunk(item)">生成资源</button>
              </div>
            </div>
            <p class="chunk-text">{{ item.content }}</p>
            <div class="tag-wrap">
              <el-tag v-for="kw in item.keywords" :key="kw" size="small" type="info" effect="plain">{{ kw }}</el-tag>
            </div>
          </article>
        </div>
        <p v-else-if="knowledgeSearched && !searchingKnowledge" class="empty-note">
          没有检索到匹配片段，换个关键词再试试。
        </p>
      </section>
    </template>

    <!-- C2. Question import -->
    <template v-else-if="activeTab === 'questions'">
      <section class="section-card question-panel">
        <header class="block-head with-switch">
          <div>
            <h3>题目导入</h3>
            <p class="sub">当前题库共 {{ totalQuestions }} 题 · 单次文件导入最多 500 道</p>
          </div>
          <div class="sub-tabs" role="tablist" aria-label="题目导入方式">
            <button
              v-for="sub in questionSubTabs"
              :key="sub.value"
              type="button"
              class="sub-tab"
              :class="{ active: questionMode === sub.value }"
              @click="questionMode = sub.value"
            >
              {{ sub.label }}
            </button>
          </div>
        </header>

        <!-- File -->
        <div v-if="questionMode === 'file'" class="mode-body">
          <el-upload
            ref="fileUpload"
            drag
            :auto-upload="false"
            :limit="1"
            accept=".json,.csv"
            :on-change="handleFileChange"
            :on-remove="() => { selectedFile = null; previewData = [] }"
          >
            <el-icon :size="40" color="var(--ink-faint)"><UploadFilled /></el-icon>
            <div class="upload-text">
              <p>将文件拖到此处，或 <em>点击上传</em></p>
              <p class="upload-hint">支持 .json 和 .csv</p>
            </div>
          </el-upload>

          <div v-if="previewData.length > 0" class="preview-area">
            <div class="preview-header">
              <span><strong>预览：</strong>{{ selectedFile?.name }} — 共 {{ previewData.length }} 道题</span>
              <button type="button" class="btn-primary" :disabled="importing" @click="doFileImport">
                {{ importing ? '导入中…' : '确认导入' }}
              </button>
            </div>
            <el-table :data="previewData.slice(0, 10)" stripe size="small" max-height="300">
              <el-table-column prop="title" label="标题" show-overflow-tooltip />
              <el-table-column prop="subject" label="科目" width="90" />
              <el-table-column prop="difficulty" label="难度" width="80">
                <template #default="{ row }">
                  <el-tag :type="diffTag(row.difficulty)" size="small">{{ diffText[row.difficulty] }}</el-tag>
                </template>
              </el-table-column>
              <el-table-column prop="question_type" label="题型" width="110" />
            </el-table>
            <p v-if="previewData.length > 10" class="more-hint">… 还有 {{ previewData.length - 10 }} 道题</p>
          </div>
        </div>

        <!-- JSON -->
        <div v-else-if="questionMode === 'json'" class="mode-body">
          <div class="editor-toolbar">
            <span class="sub">粘贴 JSON 格式的题目数据</span>
            <div class="action-row tight">
              <button type="button" class="btn-text" @click="loadTemplateToEditor">加载模板</button>
              <button type="button" class="btn-primary" :disabled="importing" @click="doJsonImport">
                {{ importing ? '导入中…' : '导入' }}
              </button>
            </div>
          </div>
          <el-input
            v-model="jsonText"
            type="textarea"
            :rows="14"
            placeholder='[{"title":"题目标题","content":"题目内容","question_type":"single_choice","difficulty":"medium","subject":"科目","options":["A.选项","B.选项"],"correct_answer":"B","explanation":"解析"}]'
            class="json-textarea"
          />
          <p v-if="jsonParseError" class="parse-error">{{ jsonParseError }}</p>
          <p v-else-if="jsonText.trim()" class="parse-success">已识别 {{ jsonQuestionCount }} 道有效题目</p>
        </div>

        <!-- Manual -->
        <div v-else class="mode-body">
          <el-form :model="manualForm" label-position="top">
            <el-row :gutter="16">
              <el-col :xs="24" :sm="12">
                <el-form-item label="题目标题 *">
                  <el-input v-model="manualForm.title" placeholder="如：Python基础：列表操作" />
                </el-form-item>
              </el-col>
              <el-col :xs="24" :sm="6">
                <el-form-item label="科目 *">
                  <el-select v-model="manualForm.subject" placeholder="选择/输入科目" filterable allow-create class="field-full">
                    <el-option v-for="s in allSubjects" :key="s" :label="s" :value="s" />
                  </el-select>
                </el-form-item>
              </el-col>
              <el-col :xs="24" :sm="6">
                <el-form-item label="难度 *">
                  <el-select v-model="manualForm.difficulty" class="field-full">
                    <el-option label="简单 (easy)" value="easy" />
                    <el-option label="中等 (medium)" value="medium" />
                    <el-option label="困难 (hard)" value="hard" />
                  </el-select>
                </el-form-item>
              </el-col>
            </el-row>

            <el-form-item label="题目内容 *">
              <el-input v-model="manualForm.content" type="textarea" :rows="3" placeholder="输入完整的题目内容..." />
            </el-form-item>

            <el-row :gutter="16">
              <el-col :xs="24" :sm="8">
                <el-form-item label="题型 *">
                  <el-select v-model="manualForm.question_type" class="field-full">
                    <el-option label="单选题" value="single_choice" />
                    <el-option label="多选题" value="multiple_choice" />
                    <el-option label="填空题" value="fill_blank" />
                    <el-option label="简答题" value="essay" />
                  </el-select>
                </el-form-item>
              </el-col>
              <el-col :xs="24" :sm="16">
                <el-form-item label="正确答案 *">
                  <el-input v-model="manualForm.correct_answer" placeholder="单选填字母(如B)，多选用逗号分隔(如A,C)" />
                </el-form-item>
              </el-col>
            </el-row>

            <el-form-item label="选项（选择题必填，每行一个）">
              <el-input
                v-model="manualForm.optionsRaw"
                type="textarea"
                :rows="2"
                placeholder="A. 选项一&#10;B. 选项二&#10;C. 选项三&#10;D. 选项四"
              />
            </el-form-item>

            <el-form-item label="答案解析">
              <el-input v-model="manualForm.explanation" type="textarea" :rows="2" placeholder="可选" />
            </el-form-item>

            <div class="action-row">
              <button type="button" class="btn-primary" :disabled="!validateManual" @click="addManualQuestion">
                添加到待导入列表
              </button>
              <span v-if="pendingQuestions.length" class="status-pill info">待导入 {{ pendingQuestions.length }} 题</span>
              <button
                v-if="pendingQuestions.length"
                type="button"
                class="btn-secondary"
                :disabled="importing"
                @click="doBatchImport"
              >
                {{ importing ? '导入中…' : '批量导入全部' }}
              </button>
              <button
                v-if="pendingQuestions.length"
                type="button"
                class="btn-text"
                @click="pendingQuestions = []"
              >
                清空列表
              </button>
            </div>
          </el-form>

          <div v-if="pendingQuestions.length" class="pending-list">
            <el-table :data="pendingQuestions" stripe size="small" max-height="280">
              <el-table-column prop="title" label="标题" show-overflow-tooltip />
              <el-table-column prop="subject" label="科目" width="90" />
              <el-table-column prop="difficulty" label="难度" width="80">
                <template #default="{ row }">
                  <el-tag :type="diffTag(row.difficulty)" size="small">{{ diffText[row.difficulty] }}</el-tag>
                </template>
              </el-table-column>
              <el-table-column label="操作" width="70" fixed="right">
                <template #default="{ $index }">
                  <el-button text type="danger" size="small" @click="pendingQuestions.splice($index, 1)">删除</el-button>
                </template>
              </el-table-column>
            </el-table>
          </div>
        </div>
      </section>
    </template>

    <!-- C3. History -->
    <section v-else-if="activeTab === 'history'" class="section-card history-panel">
      <header class="block-head">
        <div>
          <h3>导入历史</h3>
          <p class="sub">课程资料与题目导入记录</p>
        </div>
        <button type="button" class="btn-text" :disabled="loadingHistory" @click="loadHistory">刷新</button>
      </header>
      <el-empty v-if="importHistory.length === 0 && !loadingHistory" description="暂无导入记录" :image-size="64" />
      <el-timeline v-else v-loading="loadingHistory">
        <el-timeline-item
          v-for="record in importHistory"
          :key="record.id"
          :timestamp="formatTime(record.created_at)"
          placement="top"
          :type="record.status === 'completed' ? 'primary' : 'danger'"
        >
          <div class="history-card">
            <div class="history-info">
              <strong>{{ record.file_name || 'JSON批量导入' }}</strong>
              <el-tag size="small" effect="plain">
                {{
                  record.source === 'json_file'
                    ? 'JSON'
                    : record.source === 'csv_file'
                      ? 'CSV'
                      : record.source === 'materials'
                        ? '课程资料'
                        : '手动'
                }}
              </el-tag>
              <span class="stat">
                共 {{ record.total_count }} 项 ·
                成功 <em class="ok">{{ record.success_count }}</em> ·
                失败 <em class="err">{{ record.failed_count }}</em>
              </span>
              <span v-if="record.subjects_covered?.length" class="subjects">
                科目：
                <el-tag v-for="s in record.subjects_covered" :key="s" size="small" effect="plain">{{ s }}</el-tag>
              </span>
            </div>
          </div>
        </el-timeline-item>
      </el-timeline>
    </section>

    <!-- C4. Template -->
    <section v-else-if="activeTab === 'template'" class="section-card template-panel">
      <header class="block-head">
        <div>
          <h3>导入格式说明</h3>
          <p class="sub">题目文件与 JSON 字段约定</p>
        </div>
        <div class="action-row tight">
          <button type="button" class="btn-primary" @click="downloadTemplate('json')">下载 JSON 模板</button>
          <button type="button" class="btn-secondary" @click="downloadTemplate('csv')">下载 CSV 模板</button>
        </div>
      </header>

      <el-descriptions :column="1" border size="small" class="field-desc">
        <el-descriptions-item label="title"><code>题目标题</code> 必填，最长 200 字</el-descriptions-item>
        <el-descriptions-item label="content"><code>题目内容</code> 必填</el-descriptions-item>
        <el-descriptions-item label="question_type">
          <code>题型</code> single_choice / multiple_choice / fill_blank / essay
        </el-descriptions-item>
        <el-descriptions-item label="difficulty"><code>难度</code> easy / medium / hard</el-descriptions-item>
        <el-descriptions-item label="subject"><code>科目</code> 必填，如 Python、数学、英语</el-descriptions-item>
        <el-descriptions-item label="options">
          <code>选项</code> 数组格式 ["A.xxx","B.xxx"]，填空题可不填
        </el-descriptions-item>
        <el-descriptions-item label="correct_answer"><code>正确答案</code> 必填</el-descriptions-item>
        <el-descriptions-item label="explanation"><code>解析</code> 可选</el-descriptions-item>
      </el-descriptions>

      <h4 class="sample-title">JSON 示例</h4>
      <pre class="code-block">{{ templateExample }}</pre>

      <h4 class="sample-title">CSV 表头示例</h4>
      <pre class="code-block">title,content,question_type,difficulty,subject,options,correct_answer,explanation
Python基础,以下哪个方法可以在列表末尾添加元素？,single_choice,easy,Python,"A.insert();B.append();C.extend();D.add()",B,append()</pre>
    </section>

    <el-dialog v-model="materialDetailVisible" :title="selectedMaterial?.title" width="820px" top="6vh">
      <div v-if="selectedMaterial" class="material-detail">
        <div class="tag-wrap detail-tags">
          <el-tag
            v-for="chapter in (selectedMaterial.chapters || []).slice(0, 12)"
            :key="chapter.title"
            effect="plain"
          >
            {{ chapter.title }}
          </el-tag>
        </div>
        <el-collapse>
          <el-collapse-item
            v-for="chunk in (selectedMaterial.chunks || []).slice(0, 20)"
            :key="chunk.id"
            :title="`${chunk.chunk_index + 1}. ${chunk.chapter_title || '全文'}`"
          >
            <p class="chunk-text">{{ chunk.content }}</p>
            <div class="tag-wrap">
              <el-tag v-for="kw in chunk.keywords" :key="kw" size="small" type="info" effect="plain">{{ kw }}</el-tag>
            </div>
          </el-collapse-item>
        </el-collapse>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import api from '../api'
import MetricStrip from '../components/ui/MetricStrip.vue'

const router = useRouter()
const user = ref(JSON.parse(localStorage.getItem('user') || '{}'))
const activeTab = ref('material')
const questionMode = ref('file')
const totalQuestions = ref(0)
const importing = ref(false)
const loadingHistory = ref(false)
const materialImporting = ref(false)
const loadingMaterials = ref(false)
const searchingKnowledge = ref(false)
const knowledgeSearched = ref(false)

const selectedFile = ref(null)
const previewData = ref([])
const materialFile = ref(null)
const materialForm = ref({ subject: '', title: '', sourceUrl: '' })
const materials = ref([])
const materialDetailVisible = ref(false)
const selectedMaterial = ref(null)
const knowledgeResults = ref([])
const knowledgeSearch = ref({ subject: '', query: '' })

const jsonText = ref('')
const jsonParseError = ref('')
const jsonQuestionCount = computed(() => {
  if (!jsonText.value.trim()) {
    jsonParseError.value = ''
    return 0
  }
  try {
    const data = JSON.parse(jsonText.value)
    jsonParseError.value = ''
    return Array.isArray(data) ? data.length : (Array.isArray(data.questions) ? data.questions.length : 0)
  } catch (e) {
    jsonParseError.value = `JSON 格式错误：${e.message}`
    return 0
  }
})

const manualForm = ref({
  title: '', content: '', question_type: 'single_choice',
  difficulty: 'medium', subject: '', correct_answer: '',
  optionsRaw: '', explanation: ''
})
const pendingQuestions = ref([])
const allSubjects = ref([])
const importHistory = ref([])

const primaryTabs = [
  { value: 'material', label: '课程资料', hint: '导入讲义与检索片段' },
  { value: 'questions', label: '题目导入', hint: '文件 / JSON / 手动' },
  { value: 'history', label: '导入历史', hint: '查看最近操作' },
  { value: 'template', label: '格式模板', hint: '字段说明与示例' }
]

const questionSubTabs = [
  { value: 'file', label: '上传文件' },
  { value: 'json', label: '粘贴 JSON' },
  { value: 'manual', label: '手动添加' }
]

const totalChunks = computed(() => materials.value.reduce((sum, item) => sum + Number(item.chunk_count || 0), 0))
const materialSubjectCount = computed(() => new Set(materials.value.map(item => item.subject).filter(Boolean)).size)

const summaryMetrics = computed(() => [
  { label: '课程资料', value: materials.value.length, unit: '份' },
  { label: '知识片段', value: totalChunks.value, unit: '' },
  { label: '覆盖科目', value: materialSubjectCount.value, unit: '' },
  { label: '题库', value: totalQuestions.value, unit: '题' }
])

const diffTag = (d) => ({ easy: 'success', medium: 'warning', hard: 'danger' }[d] || 'info')
const diffText = { easy: '简单', medium: '中等', hard: '困难' }

const templateExample = '{\n  "questions": [\n    {\n      "title": "Python：变量命名",\n      "content": "以下哪个是合法的变量名？",\n      "question_type": "single_choice",\n      "difficulty": "easy",\n      "subject": "Python",\n      "options": ["A. 2name", "B. _name", "C. class", "D. my-name"],\n      "correct_answer": "B",\n      "explanation": "变量名可以下划线开头但不能以数字开头"\n    }\n  ]\n}'

const validateManual = computed(() =>
  manualForm.value.title && manualForm.value.content &&
  manualForm.value.subject && manualForm.value.correct_answer
)

watch(activeTab, (tab) => {
  if (tab === 'history' && !importHistory.value.length) loadHistory()
})

onMounted(async () => {
  await Promise.all([loadTotalQuestions(), loadSubjects(), loadHistory(), loadMaterials()])
})

async function loadTotalQuestions() {
  try {
    const allRes = await fetch('/api/questions?skip=0&limit=999')
    if (allRes.ok) {
      const data = await allRes.json()
      totalQuestions.value = Array.isArray(data) ? data.length : 0
    }
  } catch {}
}

async function loadSubjects() {
  try {
    const data = await api.getSubjects()
    allSubjects.value = data.subjects || []
    if (!materialForm.value.subject && allSubjects.value.length) materialForm.value.subject = allSubjects.value[0]
  } catch {}
}

async function loadMaterials() {
  loadingMaterials.value = true
  try {
    const data = await api.getMaterials(user.value.id)
    materials.value = data.materials || []
  } catch {} finally {
    loadingMaterials.value = false
  }
}

function handleMaterialFileChange(uploadFile) {
  materialFile.value = uploadFile.raw
  if (!materialForm.value.title) {
    materialForm.value.title = uploadFile.name.replace(/\.(md|markdown|txt|pdf)$/i, '')
  }
}

async function doMaterialImport() {
  if (!materialFile.value || !materialForm.value.subject) return
  materialImporting.value = true
  try {
    const result = await api.importMaterial(
      materialFile.value,
      user.value.id,
      materialForm.value.subject,
      materialForm.value.title,
      materialForm.value.sourceUrl
    )
    ElMessage.success(result.message || '课程资料已导入')
    materialFile.value = null
    materialForm.value.title = ''
    materialForm.value.sourceUrl = ''
    await Promise.all([loadMaterials(), loadHistory()])
  } catch {
    ElMessage.error('课程资料导入失败')
  } finally {
    materialImporting.value = false
  }
}

async function showMaterialDetail(item) {
  try {
    const detail = await api.getMaterialDetail(item.id, user.value.id)
    selectedMaterial.value = detail
    materialDetailVisible.value = true
  } catch {
    ElMessage.error('资料详情加载失败')
  }
}

async function removeMaterial(item) {
  try {
    await api.deleteMaterial(item.id, user.value.id)
    ElMessage.success('课程资料已删除')
    await loadMaterials()
  } catch (error) {
    ElMessage.error(error.response?.data?.detail || '删除失败')
  }
}

async function runKnowledgeSearch() {
  if (!knowledgeSearch.value.query.trim()) return
  searchingKnowledge.value = true
  knowledgeSearched.value = true
  try {
    const data = await api.searchKnowledge({
      user_id: user.value.id,
      q: knowledgeSearch.value.query.trim(),
      subject: knowledgeSearch.value.subject || undefined,
      limit: 8
    })
    knowledgeResults.value = data.results || []
  } catch {
    knowledgeResults.value = []
    ElMessage.error('知识检索失败')
  } finally {
    searchingKnowledge.value = false
  }
}

function openTutorWithMaterial(item) {
  router.push({
    path: '/tutor',
    query: {
      source: 'material',
      subject: item.subject || '',
      context: `我想围绕课程资料《${item.title}》继续学习，请结合相关知识片段给我讲解。`
    }
  })
}

function openTutorWithChunk(item) {
  router.push({
    path: '/tutor',
    query: {
      source: 'knowledge-search',
      subject: item.subject || '',
      context: `请基于以下课程资料片段继续讲解：${item.title} / ${item.chapter || '未分章'}\n${item.content}`,
      prompt: `请先解释这个知识点，再告诉我容易错在哪里：${knowledgeSearch.value.query.trim()}`
    }
  })
}

function openResourceWithChunk(item) {
  router.push({
    path: '/resources',
    query: {
      source: 'knowledge-search',
      subject: item.subject || '',
      topic: knowledgeSearch.value.query.trim() || item.chapter || item.title,
      type: 'lecture_doc'
    }
  })
}

async function loadHistory() {
  loadingHistory.value = true
  try {
    const data = await api.getImportHistory(user.value.id)
    importHistory.value = data.records || []
  } catch {} finally {
    loadingHistory.value = false
  }
}

function handleFileChange(uploadFile) {
  selectedFile.value = uploadFile
  const reader = new FileReader()
  reader.onload = (e) => {
    const text = e.target.result
    try {
      const data = JSON.parse(text)
      previewData.value = Array.isArray(data) ? data : (data.questions || [])
      if (previewData.value.length === 0) ElMessage.warning('文件中没有有效的题目数据')
    } catch {
      const lines = text.split('\n').filter((l) => l.trim())
      ElMessage.info('CSV文件已加载，约 ' + (lines.length - 1) + ' 条数据（点击确认导入）')
      previewData.value = lines.slice(1, 11).map(function(line, i) {
        return {
          title: line.split(',')[0] || ('第' + (i + 1) + '题'),
          subject: '未知',
          difficulty: 'medium',
          question_type: 'unknown'
        }
      })
    }
  }
  reader.readAsText(uploadFile.raw)
}

async function doFileImport() {
  if (!selectedFile.value) return
  importing.value = true
  try {
    const formData = new FormData()
    formData.append('file', selectedFile.value.raw)
    formData.append('user_id', user.value.id)
    const res = await fetch('/api/import/file', { method: 'POST', body: formData })
    const result = await res.json()
    if (res.ok) {
      ElMessage.success(result.message)
      selectedFile.value = null
      previewData.value = []
      await Promise.all([loadTotalQuestions(), loadHistory()])
    } else {
      ElMessage.error(result.detail || '导入失败')
    }
  } catch (e) {
    ElMessage.error('导入失败: ' + e.message)
  } finally {
    importing.value = false
  }
}

function loadTemplateToEditor() {
  jsonText.value = templateExample
}

async function doJsonImport() {
  if (!jsonText.value.trim()) { ElMessage.warning('请输入JSON数据'); return }
  let questions = []
  try {
    const data = JSON.parse(jsonText.value)
    questions = Array.isArray(data) ? data : (data.questions || [])
  } catch (e) {
    ElMessage.error('JSON格式错误: ' + e.message); return
  }
  if (questions.length === 0) { ElMessage.warning('没有有效的题目数据'); return }
  importing.value = true
  try {
    const result = await api.importQuestions({ questions }, user.value.id)
    ElMessage.success(result.message)
    jsonText.value = ''
    await Promise.all([loadTotalQuestions(), loadHistory()])
  } catch {
    ElMessage.error('导入失败')
  } finally {
    importing.value = false
  }
}

function addManualQuestion() {
  let opts = null
  if (manualForm.value.optionsRaw) {
    opts = manualForm.value.optionsRaw.split('\n').map(function(s) { return s.trim() }).filter(Boolean)
  }
  pendingQuestions.value.push({
    title: manualForm.value.title,
    content: manualForm.value.content,
    question_type: manualForm.value.question_type,
    difficulty: manualForm.value.difficulty,
    subject: manualForm.value.subject,
    options: opts,
    correct_answer: manualForm.value.correct_answer,
    explanation: manualForm.value.explanation || ''
  })
  const keepSubject = manualForm.value.subject
  const keepType = manualForm.value.question_type
  manualForm.value = {
    title: '', content: '', question_type: keepType,
    difficulty: 'medium', subject: keepSubject, correct_answer: '',
    optionsRaw: '', explanation: ''
  }
  ElMessage.success('已添加第 ' + pendingQuestions.value.length + ' 道题')
}

async function doBatchImport() {
  if (pendingQuestions.value.length === 0) return
  importing.value = true
  try {
    const result = await api.importQuestions({ questions: pendingQuestions.value }, user.value.id)
    ElMessage.success('成功导入 ' + result.success_count + ' 道题')
    pendingQuestions.value = []
    await Promise.all([loadTotalQuestions(), loadHistory()])
  } catch {
    ElMessage.error('批量导入失败')
  } finally {
    importing.value = false
  }
}

function downloadTemplate(format) {
  let content, filename, type
  if (format === 'json') {
    content = templateExample
    filename = 'questions_template.json'
    type = 'application/json'
  } else {
    content = 'title,content,question_type,difficulty,subject,options,correct_answer,explanation\n示例标题,示例内容,single_choice,easy,Python,"A.选项A;B.选项B;C.选项C;D.选项D",B,解析内容'
    filename = 'questions_template.csv'
    type = 'text/csv'
  }
  const blob = new Blob([content], { type: type })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
}

function formatTime(dateStr) {
  if (!dateStr) return ''
  return new Date(dateStr).toLocaleString('zh-CN')
}
</script>

<style scoped>
.tools-hero {
  display: grid;
  gap: 16px;
}

.hero-main {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 16px;
  align-items: start;
}

.hero-title-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
}

.hero-copy h2 {
  margin: 0;
  font-size: 1.35rem;
  letter-spacing: -0.02em;
  color: var(--ink-strong);
}

.hero-summary {
  margin: 8px 0 0;
  color: var(--color-muted);
  line-height: 1.7;
  max-width: 62ch;
}

.hero-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  justify-content: flex-end;
  align-items: center;
}

.workspace-nav {
  padding: 12px !important;
}

.workspace-tabs {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
}

.workspace-tab {
  display: grid;
  gap: 2px;
  padding: 12px 14px;
  text-align: left;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--surface-muted);
  cursor: pointer;
  font: inherit;
  transition: border-color 0.16s ease, background 0.16s ease;
}

.workspace-tab:hover {
  border-color: var(--line-strong);
  background: var(--brand-tint);
}

.workspace-tab.active {
  border-color: var(--line-strong);
  background: var(--brand-soft);
  box-shadow: inset 0 0 0 1px var(--line-strong);
}

.workspace-tab strong {
  color: var(--ink-strong);
  font-size: 14px;
}

.workspace-tab span {
  color: var(--color-muted);
  font-size: 12px;
}

.block-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  margin-bottom: 14px;
  flex-wrap: wrap;
}

.block-head h3 {
  margin: 0;
  font-size: 1rem;
  color: var(--ink-strong);
}

.sub {
  margin: 4px 0 0;
  color: var(--color-muted);
  font-size: 13px;
  line-height: 1.55;
}

.material-layout {
  display: grid;
  grid-template-columns: minmax(280px, 0.9fr) minmax(0, 1.1fr);
  gap: 16px;
  align-items: start;
}

.field-full {
  width: 100%;
}

.upload-text p {
  margin: 6px 0 0;
  color: var(--ink-soft);
  font-size: 14px;
}

.upload-text em {
  color: var(--brand-600);
  font-style: normal;
}

.upload-hint {
  font-size: 12px !important;
  color: var(--ink-faint) !important;
}

.action-row {
  display: flex;
  gap: 10px;
  margin-top: 14px;
  align-items: center;
  flex-wrap: wrap;
}

.action-row.tight {
  margin-top: 0;
}

.material-list,
.knowledge-result-list {
  display: grid;
  gap: 10px;
}

.material-card,
.knowledge-result-card,
.history-card {
  padding: 14px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--surface-muted);
}

.material-title,
.material-meta,
.material-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.material-title {
  justify-content: space-between;
}

.material-title strong {
  color: var(--ink-strong);
}

.material-meta {
  margin: 8px 0;
  color: var(--color-muted);
  font-size: 13px;
}

.material-actions {
  justify-content: flex-end;
  margin-top: 8px;
}

.btn-text.danger {
  color: var(--danger-500);
}

.tag-wrap {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.search-bar {
  display: flex;
  gap: 10px;
  align-items: center;
  flex-wrap: wrap;
  margin-bottom: 12px;
}

.search-bar .el-select {
  width: 160px;
}

.search-bar .el-input {
  flex: 1 1 280px;
}

.knowledge-result-head {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  align-items: flex-start;
}

.knowledge-result-head strong {
  display: block;
  color: var(--ink-strong);
}

.knowledge-result-head p {
  margin: 6px 0 0;
  color: var(--color-muted);
  font-size: 13px;
}

.result-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  flex-shrink: 0;
}

.chunk-text {
  white-space: pre-wrap;
  line-height: 1.75;
  color: var(--ink-default);
  font-size: 13px;
  margin: 10px 0 0;
}

.empty-note {
  color: var(--color-muted);
  font-size: 13px;
  line-height: 1.6;
  margin: 8px 0 0;
}

.sub-tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.sub-tab {
  min-height: 32px;
  padding: 0 12px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-pill);
  background: var(--surface-muted);
  color: var(--ink-soft);
  font: inherit;
  font-size: 13px;
  cursor: pointer;
}

.sub-tab.active {
  color: var(--ink-strong);
  border-color: var(--line-strong);
  background: var(--brand-soft);
}

.mode-body {
  margin-top: 4px;
}

.preview-area {
  margin-top: 16px;
  border-top: 1px solid var(--color-border);
  padding-top: 14px;
}

.preview-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-bottom: 10px;
  flex-wrap: wrap;
}

.more-hint {
  text-align: center;
  color: var(--color-muted);
  font-size: 13px;
  margin-top: 8px;
}

.editor-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-bottom: 10px;
  flex-wrap: wrap;
}

.json-textarea :deep(textarea) {
  font-family: var(--font-mono);
  font-size: 13px;
  line-height: 1.6;
}

.parse-error {
  color: var(--danger-500);
  font-size: 13px;
  margin: 8px 0 0;
}

.parse-success {
  color: var(--success-500);
  font-size: 13px;
  margin: 8px 0 0;
}

.pending-list {
  margin-top: 16px;
  border-top: 1px solid var(--color-border);
  padding-top: 12px;
}

.history-info {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.history-info strong {
  font-size: 14px;
  color: var(--ink-strong);
}

.stat {
  font-size: 13px;
  color: var(--ink-soft);
}

.stat em.ok {
  color: var(--success-500);
  font-style: normal;
  font-weight: 700;
}

.stat em.err {
  color: var(--danger-500);
  font-style: normal;
  font-weight: 700;
}

.subjects {
  display: flex;
  gap: 4px;
  align-items: center;
  flex-wrap: wrap;
  font-size: 13px;
  color: var(--ink-soft);
}

.field-desc {
  margin-top: 4px;
}

.field-desc code {
  background: var(--surface-muted);
  padding: 2px 6px;
  border-radius: 4px;
  font-size: 13px;
}

.sample-title {
  margin: 18px 0 8px;
  font-size: 14px;
  color: var(--ink-strong);
}

.code-block {
  margin: 0;
  background: #1e1e2e;
  color: #cdd6f4;
  padding: 16px;
  border-radius: var(--radius-md);
  font-family: var(--font-mono);
  font-size: 13px;
  overflow-x: auto;
  white-space: pre-wrap;
  line-height: 1.7;
}

.detail-tags {
  margin-bottom: 14px;
}

@media (max-width: 1100px) {
  .hero-main {
    grid-template-columns: 1fr;
  }

  .hero-actions {
    justify-content: flex-start;
  }

  .workspace-tabs {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .material-layout {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 760px) {
  .workspace-tabs {
    grid-template-columns: 1fr;
  }

  .search-bar,
  .preview-header,
  .knowledge-result-head,
  .editor-toolbar,
  .block-head.with-switch {
    flex-direction: column;
    align-items: stretch;
  }

  .search-bar .el-select,
  .search-bar .el-input {
    width: 100%;
  }

  .result-actions {
    width: 100%;
  }
}
</style>
