import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import test from 'node:test'

const singleChoice = await readFile(new URL('../src/components/questions/SingleChoiceQuestion.vue', import.meta.url), 'utf8')
const multipleChoice = await readFile(new URL('../src/components/questions/MultipleChoiceQuestion.vue', import.meta.url), 'utf8')

for (const [name, source] of [
  ['single choice', singleChoice],
  ['multiple choice', multipleChoice]
]) {
  test(`${name} options use their A/B/C/D index instead of the first text character`, () => {
    assert.match(source, /v-for="\(option, index\) in options"/)
    assert.match(source, /:value="choiceValue\(index\)"/)
    assert.match(source, /function choiceValue\(index\)\s*\{\s*return String\.fromCharCode\(65 \+ index\)/)
    assert.doesNotMatch(source, /option\.charAt\(0\)/)
  })
}
