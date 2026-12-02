export function readQueryText(query, key) {
  const value = query?.[key]
  return typeof value === 'string' ? value : ''
}

export function buildResourceRoute({
  source = '',
  subject = '',
  topic = '',
  stageName = '',
  pathId = '',
  stageIndex = '',
  pathTitle = '',
  type = 'lecture_doc',
  autoGenerate = false,
  openGenerator = false,
  bankScope = '',
  bankId = ''
} = {}) {
  const query = {
    source,
    subject,
    topic,
    stage_name: stageName,
    path_id: String(pathId || ''),
    stage_index: String(stageIndex || ''),
    path_title: pathTitle,
    type,
    auto_generate: autoGenerate ? '1' : '0',
    open_generator: openGenerator ? '1' : '0'
  }
  if (bankScope) query.bank_scope = bankScope
  if (bankId) query.bank_id = String(bankId)
  return {
    path: '/resources',
    query
  }
}

export function buildPracticeRoute({
  source = '',
  subject = '',
  topic = '',
  stageName = '',
  tab = 'bank',
  mode = '',
  bankScope = '',
  bankId = ''
} = {}) {
  const query = {
    tab,
    source,
    subject,
    topic,
    stage_name: stageName
  }
  if (mode) query.mode = mode
  if (bankScope) query.bank_scope = bankScope
  if (bankId) query.bank_id = String(bankId)
  return {
    path: '/practice-center',
    query
  }
}

export function buildTutorRoute({
  source = '',
  subject = '',
  topic = '',
  stageName = '',
  pathTitle = '',
  prompt = ''
} = {}) {
  return {
    path: '/tutor',
    query: {
      source,
      subject,
      topic,
      stage_name: stageName,
      path_title: pathTitle,
      prompt
    }
  }
}

export function buildLearnRoute({
  pathId = '',
  subject = '',
  stageIndex = '',
  source = ''
} = {}) {
  return {
    path: '/learn',
    query: {
      path_id: String(pathId || ''),
      subject,
      stage_index: String(stageIndex || ''),
      source
    }
  }
}

export function getResourceSourceMeta(query = {}) {
  const source = readQueryText(query, 'source')
  const subject = readQueryText(query, 'subject') || '当前科目'
  const topic = readQueryText(query, 'topic')
  const stageName = readQueryText(query, 'stage_name')

  const topicCopy = topic ? `，并带入了“${topic}”这个主题` : ''
  const stageCopy = stageName ? `，当前学习重点是“${stageName}”` : ''

  if (source === 'knowledge-graph') {
    return {
      label: '来自图谱',
      summary: `你是从知识图谱跳转过来的，这里会优先展示 ${subject} 相关的继续学习资源${topicCopy}。`
    }
  }
  if (source === 'knowledge-search') {
    return {
      label: '来自资料搜索',
      summary: `你刚从资料搜索进入这里，系统会围绕 ${subject} 继续整理能直接拿来学习的内容${topicCopy}。`
    }
  }
  if (source === 'learning-plan' || source === 'learn' || source === 'home') {
    return {
      label: '来自学习主线',
      summary: `你是从学习主线进入这里的，这里会优先收拢 ${subject} 当前阶段最该看的资源${stageCopy}${topicCopy}。`
    }
  }
  if (source === 'material') {
    return {
      label: '来自课程资料',
      summary: `你是从资料上传页进入这里的，可以继续围绕 ${subject} 生成讲解、代码或练习材料${topicCopy}。`
    }
  }
  if (source === 'recommendation') {
    return {
      label: '来自推荐结果',
      summary: `这里已经按推荐结果带入 ${subject} 的当前重点，你可以直接开始查看或生成资源${topicCopy}。`
    }
  }
  if (source === 'practice') {
    return {
      label: '来自练习',
      summary: `你刚做完相关题目，这里可以继续看讲解巩固${topicCopy}。`
    }
  }
  return {
    label: '',
    summary: ''
  }
}

/** Shared helper: plan a path using profile + stats. */
export async function planLearningPathForUser(api, userId, subject, { onProgress } = {}) {
  let profileData = null
  let statsData = {}
  onProgress?.({ phase: 'profile', progress: 15 })
  try {
    const profileRes = await api.getProfile(userId)
    if (profileRes.exists) profileData = profileRes.profile
  } catch (error) {
    console.error(error)
  }
  onProgress?.({ phase: 'stats', progress: 30 })
  try {
    statsData = await api.getPracticeStatistics(userId)
  } catch (error) {
    console.error(error)
  }
  onProgress?.({ phase: 'planning', progress: 60 })
  const path = await api.planPath({
    user_id: userId,
    subject,
    profile: profileData,
    progress_data: statsData
  })
  onProgress?.({ phase: 'planning', progress: 75 })
  return path
}
