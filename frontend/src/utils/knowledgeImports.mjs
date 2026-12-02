export const MAX_KNOWLEDGE_FILES = 10
export const MAX_KNOWLEDGE_BYTES = 20 * 1024 * 1024
export const KNOWLEDGE_EXTENSIONS = new Set([
  'txt', 'md', 'doc', 'docx', 'pdf', 'xls', 'xlsx', 'csv',
  'jpg', 'jpeg', 'png', 'bmp', 'ppt', 'pptx'
])

export function validateKnowledgeBatch(files = []) {
  const accepted = []
  const rejected = []
  files.forEach((file, index) => {
    const extension = String(file?.name || '').split('.').pop().toLowerCase()
    let reason = ''
    if (index >= MAX_KNOWLEDGE_FILES) reason = '单次最多导入 10 份资料'
    else if (!KNOWLEDGE_EXTENSIONS.has(extension)) reason = '不支持该文件格式'
    else if (!file?.size) reason = '文件内容为空'
    else if (file.size > MAX_KNOWLEDGE_BYTES) reason = '单文件不能超过 20MB'
    if (reason) rejected.push({ file, reason })
    else accepted.push(file)
  })
  return { accepted, rejected }
}
