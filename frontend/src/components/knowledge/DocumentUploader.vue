<template>
  <section class="uploader-shell" :class="variant">
    <div v-if="variant === 'hero'" class="uploader-copy">
      <h3>把课程资料交给 AI 深度整理</h3>
      <p>
        PDF、Word、PPT、表格和图片均可。知识库服务负责资料解析与检索，所选 AI 模型负责生成学习资料与知识图谱。
      </p>
    </div>
    <div class="uploader-form">
      <el-upload
        ref="uploadRef"
        drag
        multiple
        :auto-upload="false"
        :disabled="loading"
        :limit="10"
        :show-file-list="false"
        accept=".txt,.md,.doc,.docx,.pdf,.xls,.xlsx,.csv,.jpg,.jpeg,.png,.bmp,.ppt,.pptx"
        :on-change="onChange"
        :on-exceed="onExceed"
      >
        <el-icon :size="variant === 'hero' ? 28 : 22"><UploadFilled /></el-icon>
        <div class="upload-label">
          <strong>{{ loading ? '正在提交资料…' : '拖入资料或点击批量选择' }}</strong>
          <span>选择后立即上传，单次最多 10 份，单文件不超过 20MB</span>
        </div>
      </el-upload>
    </div>
  </section>
</template>

<script setup>
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import { UploadFilled } from '@element-plus/icons-vue'
import { validateKnowledgeBatch } from '../../utils/knowledgeImports.mjs'

defineProps({
  loading: Boolean,
  variant: {
    type: String,
    default: 'hero',
    validator: (v) => ['hero', 'compact'].includes(v)
  }
})

const emit = defineEmits(['submit'])
const uploadRef = ref(null)
let selectionQueued = false
let latestFiles = []

function onChange(_uploadFile, uploadFiles) {
  latestFiles = uploadFiles
  if (selectionQueued) return
  selectionQueued = true
  queueMicrotask(() => {
    selectionQueued = false
    const rawFiles = latestFiles.map((item) => item.raw).filter(Boolean)
    const { accepted, rejected } = validateKnowledgeBatch(rawFiles)
    rejected.forEach(({ file, reason }) => ElMessage.warning(`${file.name}：${reason}`))
    uploadRef.value?.clearFiles()
    if (accepted.length) emit('submit', { files: accepted })
  })
}

function onExceed(files) {
  ElMessage.warning(`单次最多导入 10 份资料，本次有 ${files.length} 份未加入`)
}
</script>

<style scoped>
.uploader-shell {
  display: grid;
  gap: 20px;
}

.uploader-shell.hero {
  grid-template-columns: minmax(0, 0.9fr) minmax(280px, 1.1fr);
  gap: 28px;
  padding: 18px 16px;
  align-items: center;
}

.uploader-shell.compact {
  grid-template-columns: 1fr;
  gap: 14px;
}

.uploader-copy h3 {
  margin: 0 0 10px;
  font-size: 1.2rem;
  line-height: 1.35;
  color: var(--ink-strong);
}

.uploader-copy p {
  margin: 0;
  color: var(--ink-soft);
  line-height: 1.7;
  font-size: 0.875rem;
}

.uploader-form {
  display: grid;
  gap: 12px;
}

.uploader-shell.hero .uploader-form {
  grid-template-columns: 1fr;
}

.uploader-form :deep(.el-upload) {
  width: 100%;
}

.uploader-form :deep(.el-upload-dragger) {
  width: 100%;
  height: auto;
  min-height: 88px;
  padding: 16px 18px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
  border-color: var(--line-strong);
  background: var(--surface-muted);
  border-radius: var(--radius-sm);
}

.uploader-shell.compact :deep(.el-upload-dragger) {
  min-height: 100px;
  flex-direction: column;
  gap: 8px;
}

.upload-label {
  display: grid;
  gap: 4px;
  text-align: left;
  font-size: 0.84rem;
}

.uploader-shell.compact .upload-label {
  text-align: center;
}

.upload-label strong {
  color: var(--ink-strong);
  font-weight: 600;
}

.upload-label span {
  color: var(--ink-faint);
  font-size: 0.75rem;
}

@media (max-width: 900px) {
  .uploader-shell.hero {
    grid-template-columns: 1fr;
    gap: 16px;
    padding: 8px;
  }
}
</style>
