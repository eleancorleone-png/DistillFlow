import {mkdir, copyFile, readFile} from 'node:fs/promises'
import {existsSync} from 'node:fs'
const manifest = '.openai/hosting.json'
const hosted = existsSync(manifest)
const file = hosted ? manifest : 'hosting.template.json'
const m = JSON.parse(await readFile(file,'utf8'))
if (m.d1 !== 'DB' || !m.capabilities?.includes('mcp') || m.static ||
    (hosted && (!m.project_id || typeof m.project_id !== 'string'))) throw Error('invalid Worker manifest')
for (const dir of ['server','drizzle','.openai']) await mkdir('dist/'+dir,{recursive:true})
await copyFile('worker/index.js','dist/server/index.js')
await copyFile('drizzle/0000_single_event.sql','dist/drizzle/0000_single_event.sql')
await copyFile('drizzle/0001_atomic_archive.sql','dist/drizzle/0001_atomic_archive.sql')
await copyFile(file,hosted ? 'dist/.openai/hosting.json' : 'dist/.openai/hosting.template.json')
if (!hosted) console.info('Local template only; no hosted identity configured.')
