import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import test from 'node:test'

const rootUrl = new URL('../', import.meta.url)

test('root dev command starts both the FastAPI backend and Vite frontend', async () => {
  const packageJson = JSON.parse(
    await readFile(new URL('package.json', rootUrl), 'utf8')
  )

  assert.match(packageJson.scripts?.dev ?? '', /concurrently/)
  assert.match(packageJson.scripts?.['dev:backend'] ?? '', /python -m uvicorn/)
  assert.match(packageJson.scripts?.['dev:backend'] ?? '', /--reload/)
  assert.match(packageJson.scripts?.['dev:frontend'] ?? '', /npm --prefix frontend run dev/)
})

test('Vite proxy uses the same explicit backend address as the dev command', async () => {
  const viteConfig = await readFile(
    new URL('frontend/vite.config.js', rootUrl),
    'utf8'
  )

  assert.match(viteConfig, /target:\s*['"]http:\/\/127\.0\.0\.1:8000['"]/)
})
