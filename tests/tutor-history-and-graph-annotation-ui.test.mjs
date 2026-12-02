import assert from 'node:assert/strict'
import fs from 'node:fs'
import test from 'node:test'

const apiSource = fs.readFileSync(new URL('../frontend/src/api.js', import.meta.url), 'utf8')
const tutorSource = fs.readFileSync(new URL('../frontend/src/views/AITutor.vue', import.meta.url), 'utf8')
const profileSource = fs.readFileSync(new URL('../frontend/src/views/ProfileChat.vue', import.meta.url), 'utf8')
const graphSource = fs.readFileSync(new URL('../frontend/src/views/KnowledgeGraph.vue', import.meta.url), 'utf8')

test('AI tutor keeps independently restorable tutor conversations', () => {
  assert.match(apiSource, /getConversationList\s*:/)
  assert.match(tutorSource, /historyDrawer/)
  assert.match(tutorSource, /loadConversationList/)
  assert.match(tutorSource, /conversation_key/)
})

test('AI tutor freezes its conversation context while a streamed reply is active', () => {
  assert.match(tutorSource, /const streamRequestId = ref\(0\)/)
  assert.match(tutorSource, /const streamRequestToken = \+\+streamRequestId\.value/)
  assert.match(tutorSource, /const conversationKeySnapshot = activeConversationKey\.value/)
  assert.match(tutorSource, /const subjectSnapshot = selectedSubject\.value/)
  assert.match(tutorSource, /:disabled="streaming"/)
  assert.match(tutorSource, /isCurrentTutorStream\(streamRequestToken, conversationKeySnapshot\)/)
  assert.match(tutorSource, /requestToken === streamRequestId\.value/)
})

test('AI tutor places completed-answer actions below the answer bubble', () => {
  assert.match(tutorSource, /class="assistant-message-content"/)
  assert.match(tutorSource, /<div v-if="msg\.role === 'assistant'" class="assistant-message-content">/)
  assert.match(
    tutorSource,
    /<div v-if="msg\.role === 'assistant'" class="assistant-message-content">[\s\S]*?<div class="msg-bubble"[\s\S]*?<div v-if="msg\.role === 'assistant' && !msg\.streaming" class="assistant-message-actions"/
  )
  assert.match(tutorSource, /\.assistant-message-content\s*\{[\s\S]*?flex-direction:\s*column/)
})

test('portrait dialogue preserves the reading position while a new answer arrives', () => {
  assert.match(profileSource, /const followLatest = ref\(true\)/)
  assert.match(profileSource, /@scroll="handleProfileScroll"/)
  assert.match(profileSource, /clientHeight <= 72/)
  assert.match(profileSource, /scrollToLatest/)
  assert.match(profileSource, /v-if="!followLatest"/)
})

test('knowledge graph shows persisted source confidence and review state', () => {
  assert.match(apiSource, /getKnowledgeGraphAnnotations\s*:/)
  assert.match(apiSource, /saveKnowledgeGraphAnnotation\s*:/)
  assert.match(graphSource, /loadGraphAnnotations/)
  assert.match(graphSource, /annotationMeta/)
  assert.match(graphSource, /审核状态/)
})
