// Isolated, owner-private Sites Worker. Sites authenticates /mcp requests.
// Keep the Site owner-only; a site-scoped subject is not by itself an owner role.
// One fixed slot per version. No user inputs become data or SQL.
const TASK = 'CAR-AEM-R3-SMOKE-001'
const EVENT = 'CAR-AEM-R3-RECEIPT-001'
const VERSION = '2026-07-28'
const WRITE = 'seal_synthetic_receipt'
const READ = 'read_synthetic_original'
const ARCHIVE_WRITE = 'seal_and_archive_synthetic_receipt'
const ARCHIVE_READ = 'read_synthetic_archive'
const encoder = new TextEncoder()
const headers = {
  'cache-control': 'private, no-store',
  'x-content-type-options': 'nosniff',
  'referrer-policy': 'no-referrer',
  'content-security-policy': "default-src 'none'; base-uri 'none'; frame-ancestors 'none'",
}
const tools = [
  [WRITE, '在私有测试库写入并回读唯一固定合成回执。重复调用不新增记录。', false],
  [READ, '只读核对这一个合成任务已封存的原始 UTF-8 文本及 SHA-256。', true],
  [ARCHIVE_WRITE, '写入一条新的 R4 固定合成回执，同时在同一私有数据库归档原始字节和映射。', false],
  [ARCHIVE_READ, '只读核对 R4 原件、同库归档字节、映射及 SHA-256；不补写。', true],
].map(([name,description,readOnlyHint]) => ({
  name, description,
  inputSchema:{type:'object',properties:{},additionalProperties:false},
  annotations:{readOnlyHint,destructiveHint:false,idempotentHint:true,openWorldHint:false},
}))

const INSERT = 'INSERT INTO car_smoke_v1(slot,subject_pin,task_id,receipt_id,original_text,digest) VALUES(1,?,?,?,?,?) ON CONFLICT(slot) DO NOTHING'
const SELECT = 'SELECT original_text,digest FROM car_smoke_v1 WHERE slot=1 AND subject_pin=? AND task_id=? AND receipt_id=?'
const object = x => x !== null && typeof x === 'object' && !Array.isArray(x)
const json = body => Response.json(body,{headers})
const success = (id,result) => json({jsonrpc:'2.0',id,result})
const error = (id,code,message) => json({jsonrpc:'2.0',id,error:{code,message}})
const fail = (id,text) => success(id,{isError:true,content:[{type:'text',text}]})
const status = n => new Response(null,{status:n,headers})

async function digest(value) {
  const buf = await crypto.subtle.digest('SHA-256',encoder.encode(value))
  return Array.from(new Uint8Array(buf),n => n.toString(16).padStart(2,'0')).join('')
}

async function body(req) {
  const reader = req.body?.getReader()
  if (!reader) throw Error()
  const buf = new Uint8Array(16384)
  let size = 0
  for (;;) {
    const {done,value} = await reader.read()
    if (done) break
    if (value.length > buf.length - size) { await reader.cancel(); throw Error() }
    buf.set(value,size)
    size += value.length
  }
  return JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(buf.subarray(0,size)))
}

// R4: a same-host D1 copy, not independent custody. No separate archive call.
// Only the new insertion's random nonce may populate archive and mapping.
// An existing or damaged slot is never repaired by duplicate delivery.
const R4_TASK = 'CAR-AEM-R4-SMOKE-001'
const R4_EVENT = 'CAR-AEM-R4-RECEIPT-001'
const R4_PUT = `INSERT INTO car_r4_outbox(slot,subject_pin,task_id,receipt_id,original_text,digest,seal_nonce)
  SELECT 1,?,?,?,?,?,?
  WHERE NOT EXISTS (SELECT 1 FROM car_smoke_v1 WHERE slot=1 AND subject_pin<>?)
    AND NOT EXISTS (SELECT 1 FROM car_r4_archive WHERE slot=1)
    AND NOT EXISTS (SELECT 1 FROM car_r4_mapping WHERE slot=1)
  ON CONFLICT(slot) DO NOTHING`
const R4_COPY = `INSERT INTO car_r4_archive(slot,digest,body)
  SELECT slot,digest,CAST(original_text AS BLOB) FROM car_r4_outbox
  WHERE slot=1 AND seal_nonce=? AND subject_pin=?`
const R4_MAP = `INSERT INTO car_r4_mapping(slot,task_id,receipt_id,blob_sha256)
  SELECT slot,task_id,receipt_id,digest FROM car_r4_outbox
  WHERE slot=1 AND seal_nonce=? AND subject_pin=?`
const R4_CHECK = `SELECT o.original_text,o.digest,hex(a.body) AS archive_hex,
    a.digest AS archive_sha256,m.task_id,m.receipt_id,m.blob_sha256
  FROM car_r4_outbox o
  LEFT JOIN car_r4_archive a ON a.slot=o.slot
  LEFT JOIN car_r4_mapping m ON m.slot=o.slot
  WHERE o.slot=1 AND o.subject_pin=? AND o.task_id=? AND o.receipt_id=?`

async function archiveCall(id,name,pin,db) {
  const result = [1,2,3,4].reduce((a,b)=>a*b,1) === 24 ? 'pass' : 'fail'
  const raw = JSON.stringify({schema:'car.synthetic.receipt.v1',task_id:R4_TASK,receipt_id:R4_EVENT,result})
  const hash = await digest(raw)
  const bytes = encoder.encode(raw)
  const hex = Array.from(bytes,n=>n.toString(16).padStart(2,'0')).join('').toUpperCase()
  const read = () => db.prepare(R4_CHECK).bind(pin,R4_TASK,R4_EVENT).first()
  let row = await read(), inserted = false
  if (row === null && name === ARCHIVE_WRITE) {
    const nonce = crypto.randomUUID()
    const results = await db.batch([
      db.prepare(R4_PUT).bind(pin,R4_TASK,R4_EVENT,raw,hash,nonce,pin),
      db.prepare(R4_COPY).bind(nonce,pin),
      db.prepare(R4_MAP).bind(nonce,pin),
    ])
    const n = results?.[0]?.meta?.changes
    if (results?.length !== 3 || ![0,1].includes(n) ||
        results.some(r=>r?.success !== true || r.meta?.changes !== n))
      return fail(id,'HOLD_READ_ARCHIVE_ONLY')
    inserted = n === 1
    row = await read()  // a separate post-commit SELECT, never a write replay
  }
  if (!row) return fail(id,'NO_AUTHORIZED_ARCHIVE')
  if (row.original_text !== raw || row.digest !== hash ||
      row.archive_hex !== hex || row.archive_sha256 !== hash ||
      row.task_id !== R4_TASK || row.receipt_id !== R4_EVENT || row.blob_sha256 !== hash)
    return fail(id,'HOLD_ARCHIVE_MISMATCH')
  const archived = Uint8Array.from(row.archive_hex.match(/../g),pair=>parseInt(pair,16))
  const text = new TextDecoder('utf-8',{fatal:true}).decode(archived)
  if (text !== row.original_text || await digest(text) !== row.blob_sha256)
    return fail(id,'HOLD_ARCHIVE_MISMATCH')
  const record = {
    schema:'car.synthetic.archive.v1',task_id:row.task_id,receipt_id:row.receipt_id,
    original_text:row.original_text,archive_hex:row.archive_hex,sha256:row.digest,
    archive_sha256:row.archive_sha256,size:archived.length,encoding:'utf-8',
    mapping:{task_id:row.task_id,receipt_id:row.receipt_id,blob_sha256:row.blob_sha256},
    complete:true,inserted,operation:name===ARCHIVE_READ?'archive_readback':'seal',scope:'synthetic_same_host_only',independent_custody:false,
    task_closed:false,
  }
  return success(id,{content:[{type:'text',text:JSON.stringify(record)}],structuredContent:record})
}

async function call(id,name,subject,db) {
  const pin = await digest('CAR-AEM-R3:v1:' + subject)
  if (name === ARCHIVE_WRITE || name === ARCHIVE_READ) return archiveCall(id,name,pin,db)
  // Fixed local test; the caller cannot supply a result, ID or content.
  const result = [2,3,5,7].reduce((a,b) => a+b,0) === 17 ? 'pass' : 'fail'
  const raw = JSON.stringify({schema:'car.synthetic.receipt.v1',task_id:TASK,receipt_id:EVENT,result})
  const hash = await digest(raw)
  const get = db.prepare(SELECT).bind(pin,TASK,EVENT)
  let row, inserted = false
  if (name === WRITE) {
    const put = db.prepare(INSERT).bind(pin,TASK,EVENT,raw,hash)
    const [write,read] = await db.batch([put,get])
    if (write?.success !== true || read?.success !== true ||
        ![0,1].includes(write.meta?.changes) || read.results?.length !== 1)
      return fail(id,'HOLD_VERIFY_ORIGINAL_ONLY')
    inserted = write.meta.changes === 1
    row = read.results[0]
  } else {
    row = await get.first()
    if (row === null) return fail(id,'NO_AUTHORIZED_ORIGINAL')
  }
  // Compare returned database bytes, not a reconstructed response.
  if (row?.original_text !== raw || row.digest !== hash ||
      await digest(row.original_text) !== row.digest)
    return fail(id,'HOLD_ORIGINAL_MISMATCH')
  const record = {
    schema:'car.synthetic.outbox.v1',task_id:TASK,receipt_id:EVENT,
    original_text:row.original_text,sha256:row.digest,size:encoder.encode(row.original_text).length,
    encoding:'utf-8',complete:true,inserted,scope:'synthetic_only',task_closed:false,
  }
  return success(id,{content:[{type:'text',text:JSON.stringify(record)}],structuredContent:record})
}

export default {
  async fetch(req,env) {
    const url = new URL(req.url)
    if (url.pathname === '/' && req.method === 'GET' && !url.search)
      return new Response('CAR · 私有合成回执测试站\n仅通过站点插件操作两个固定测试任务。此页面不展示回执。',{headers:{...headers,'content-type':'text/plain; charset=utf-8'}})
    if (url.pathname !== '/mcp' || url.search) return status(404)
    if (req.method !== 'POST') return status(405)
    if ((req.headers.has('origin') && req.headers.get('origin') !== url.origin) ||
        req.headers.get('sec-fetch-site') === 'cross-site') return status(403)
    if (req.headers.get('content-type')?.split(';')[0].trim().toLowerCase() !== 'application/json')
      return status(415)
    let rpc
    try { rpc = await body(req) } catch { return error(null,-32700,'Parse error') }
    if (!object(rpc) || rpc.jsonrpc !== '2.0' ||
        !(Number.isSafeInteger(rpc.id) || (typeof rpc.id === 'string' && rpc.id.length <= 128)) ||
        typeof rpc.method !== 'string' || Object.keys(rpc).some(k => !['jsonrpc','id','method','params','_meta'].includes(k)))
      return error(null,-32600,'Invalid request')
    const {id,method,params} = rpc
    if (method === 'server/discover')
      return success(id,{supportedVersions:[VERSION],capabilities:{tools:{}},serverInfo:{name:'car-aem-smoke',version:'1.0.0'}})
    if (method === 'tools/list') return success(id,{tools})
    if (method !== 'tools/call') return error(id,-32601,'Method not found')
    const subject = req.headers.get('oai-authenticated-user-id')
    if (!subject || subject.length > 256 || /[\s,]/u.test(subject)) return fail(id,'SITE_IDENTITY_REQUIRED')
    if (!object(params) || Object.keys(params).some(k => !['name','arguments','_meta'].includes(k)) ||
        ![WRITE,READ,ARCHIVE_WRITE,ARCHIVE_READ].includes(params.name) || ('arguments' in params &&
        (!object(params.arguments) || Object.keys(params.arguments).length !== 0)))
      return fail(id,'FIXED_TOOL_ONLY')
    try { return await call(id,params.name,subject,env.DB) }
    catch { return fail(id,[ARCHIVE_WRITE,ARCHIVE_READ].includes(params.name) ?
      'HOLD_READ_ARCHIVE_ONLY' : 'HOLD_VERIFY_ORIGINAL_ONLY') }
  }
}
