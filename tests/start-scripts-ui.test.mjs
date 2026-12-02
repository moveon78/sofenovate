import assert from 'node:assert/strict'
import fs from 'node:fs'
import test from 'node:test'

const read = (name) => fs.readFileSync(new URL(`../${name}`, import.meta.url), 'utf8')

test('Windows one-click startup prepares local configuration and starts the full stack', () => {
  const source = read('start.ps1')

  assert.match(source, /backend\\\.env\.example/)
  assert.match(source, /backend\\\.env/)
  assert.match(source, /Invoke-Checked \$npm @\('install'\)/)
  assert.match(source, /Invoke-Checked \$npm @\('--prefix'/)
  assert.match(source, /npm\.cmd/)
  assert.match(source, /ArgumentList @\('run', 'dev'\)/)
  assert.match(source, /127\.0\.0\.1:5173/)
})

test('Linux one-click startup prepares local configuration and starts the full stack', () => {
  const source = read('start.sh')

  assert.match(source, /backend\/\.env\.example/)
  assert.match(source, /backend\/\.env/)
  assert.match(source, /npm install/)
  assert.match(source, /npm --prefix frontend install/)
  assert.match(source, /npm run dev/)
  assert.match(source, /127\.0\.0\.1:5173/)
})
