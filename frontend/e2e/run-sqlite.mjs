// A fresh, disposable copy of the approved virtual catalog; never a user DB.
import { spawnSync } from 'node:child_process'
import { mkdtempSync, rmSync, rmdirSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const frontend = resolve(dirname(fileURLToPath(import.meta.url)), '..')
const backend = resolve(frontend, '../backend')
const python = join(backend, process.platform === 'win32' ? '.venv/Scripts/python.exe' : '.venv/bin/python')
const directory = mkdtempSync(join(tmpdir(), 'maintenance-platform-e2e-'))
const catalog = join(directory, 'synthetic.sqlite3')
let result = 1
function check(args) {
  const checked = spawnSync(process.execPath, [join(frontend, 'node_modules/@playwright/test/cli.js'), 'test', ...args], {
    cwd: frontend, stdio: 'inherit', env: { ...process.env, MAINTENANCE_E2E_CATALOG_DB: catalog },
  })
  if (checked.error) throw checked.error
  return checked.status ?? 1
}
try {
  const created = spawnSync(python, ['-m', 'maintenance_platform.knowledge.create_catalog', catalog], { cwd: backend, stdio: 'inherit' })
  if (created.error) throw created.error
  if (created.status === 0) {
    result = check([
      'e2e/knowledge-flow.spec.ts', 'e2e/exception-flow.spec.ts', '--grep',
      '직접 검색은 실제|확정 상황 검색·명시적|실제 서버 410|검색 성공 뒤 sync'])
    // Failure injection runs last in a fresh server, after the shared good-catalog checks.
    if (result === 0) result = check(['e2e/sqlite-failure.spec.ts', '--workers', '1'])
  }
} finally {
  // Remove only our known file and the now-empty directory; no recursive cleanup.
  rmSync(catalog, { force: true })
  rmdirSync(directory)
}
process.exitCode = result
