import { build } from 'vite'
import { mkdtemp, mkdir, rm } from 'node:fs/promises'
import { join, resolve, sep } from 'node:path'
import { spawnSync } from 'node:child_process'
import process from 'node:process'

// pouzije zpracovani jsx pomoci vite a testovaci nastroj node bez dalsi testovaci zavislosti.
const cache = resolve('node_modules/.cache')
await mkdir(cache, { recursive: true })
const output = await mkdtemp(join(cache, 'shift-ui-'))
try {
  await build({
    logLevel: 'error',
    build: { ssr: 'tests/ui.test.jsx', outDir: output, emptyOutDir: false },
  })
  const result = spawnSync(
    process.execPath,
    ['--test', join(output, 'ui.test.js')],
    { stdio: 'inherit' },
  )
  if (result.error) throw result.error
  process.exitCode = result.status ?? 1
} finally {
  if (!output.startsWith(cache + sep))
    throw new Error('Unexpected test output path.')
  await rm(output, { recursive: true, force: true })
}
