import {test} from 'node:test'
import assert from 'node:assert/strict'
import {DatabaseSync} from 'node:sqlite'
import {createHash} from 'node:crypto'
import {readFileSync,mkdtempSync,rmSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import worker from '../dist/server/index.js'

const schema = readFileSync(new URL('../dist/drizzle/0000_single_event.sql',import.meta.url),'utf8')
const r4sql=readFileSync(new URL('../dist/drizzle/0001_atomic_archive.sql',import.meta.url),'utf8')
const seal='seal_and_archive_synthetic_receipt', verify='read_synthetic_archive'
const write='seal_synthetic_receipt', read='read_synthetic_original'
const original='{"schema":"car.synthetic.receipt.v1","task_id":"CAR-AEM-R3-SMOKE-001","receipt_id":"CAR-AEM-R3-RECEIPT-001","result":"pass"}'
const expected={schema:'car.synthetic.outbox.v1',task_id:'CAR-AEM-R3-SMOKE-001',receipt_id:'CAR-AEM-R3-RECEIPT-001',original_text:original,sha256:createHash('sha256').update(original).digest('hex'),size:Buffer.byteLength(original),encoding:'utf-8',complete:true,inserted:false,scope:'synthetic_only',task_closed:false}
console.info('synthetic receipt size and digest',expected.size,expected.sha256)

function fixture(file=':memory:',fresh=true) {
  const db = new DatabaseSync(file)
  if (fresh) db.exec(schema)
  return {db,count:()=>db.prepare('SELECT count(*) AS n FROM car_smoke_v1').get().n,
    prepare(sql) {
      const s=db.prepare(sql)
      return {bind:(...args)=>({
        first:async()=>s.get(...args)??null,
        run:()=>sql.startsWith('SELECT') ? {success:true,results:s.all(...args)}
          : {success:true,meta:s.run(...args)},
      })}
    },
    async batch(statements) {
      db.exec('BEGIN IMMEDIATE')
      try {
        const result=statements.map(s=>s.run())
        db.exec('COMMIT')
        return result
      } catch(e) { db.exec('ROLLBACK');throw e }
    }}
}
const msg=(method,params={})=>({jsonrpc:'2.0',id:41,method,params})
const req=(DB,payload,user='owner',headers={})=>worker.fetch(new Request('https://example.test/mcp',{
  method:'POST',headers:{'content-type':'application/json',...(user?{'oai-authenticated-user-id':user}:{}),...headers},
  body:typeof payload==='string'?payload:JSON.stringify(payload)}),{DB})
const rpc=async (...args)=>(await req(...args)).json()
async function call(DB,name,user='owner',args={}) {
  const {result}=await rpc(DB,msg('tools/call',{name,arguments:args}),user)
  if (!result.isError) assert.deepEqual(result.structuredContent,JSON.parse(result.content[0].text))
  return result
}

test('2026 discovery, narrow tools, no data access',async()=>{
  const discover=await rpc(null,msg('server/discover'),null)
  assert.deepEqual(discover.result.supportedVersions,['2026-07-28'])
  const list=await rpc(null,msg('tools/list'),null)
  assert.deepEqual(list.result.tools.map(t=>[t.name,t.annotations.readOnlyHint,t.inputSchema.additionalProperties]),[[write,false,false],[read,true,false],[seal,false,false],[verify,true,false]])
})
test('one immutable slot and exact original text',async()=>{
  const d=fixture()
  assert.equal((await call(d,read)).isError,true)
  assert.equal(d.count(),0)
  assert.deepEqual((await call(d,write)).structuredContent,{...expected,inserted:true})
  assert.deepEqual((await call(d,write)).structuredContent,expected)
  d.db.exec('PRAGMA query_only=ON')
  assert.deepEqual((await call(d,read)).structuredContent,expected)
  assert.equal(d.count(),1)
  assert.ok(!JSON.stringify(d.db.prepare('SELECT * FROM car_smoke_v1').get()).includes('owner'))
})
test('owner-only request identity, no argument or body identities',async()=>{
  const d=fixture()
  for(const args of [{subject:'owner'},{task_id:'elsewhere'},{result:'pass'},[],null]) {
    assert.equal((await call(d,write,'owner',args)).isError,true)
  }
  for(const id of [null,'x,y','untrusted name']) assert.equal((await call(d,write,id)).isError,true)
  assert.equal((await call(d,'put_record')).isError,true)
  assert.equal(d.count(),0)
  await call(d,write)
  for(const tool of [read,write]) {
    const denied=await call(d,tool,'different-site-subject')
    assert.equal(denied.isError,true)
    assert.ok(!JSON.stringify(denied).includes(expected.sha256))
  }
  assert.equal(d.count(),1)
})
test('one winner for concurrent calls',async()=>{
  const d=fixture()
  const results=await Promise.all(Array.from({length:8},()=>call(d,write)))
  assert.equal(results.filter(x=>x.structuredContent.inserted).length,1)
  assert.equal(d.count(),1)
})
test('restart and lost response use read only',async()=>{
  const path=mkdtempSync(join(tmpdir(),'car-test-'))
  const file=join(path,'test.sqlite')
  try {
    const d=fixture(file)
    const batch=d.batch.bind(d)
    d.batch=async args=>{await batch(args);throw Error('simulated lost reply')}
    const result=await call(d,write)
    assert.equal(result.isError,true)
    assert.ok(!JSON.stringify(result).includes('simulated'))
    d.db.close()
    const next=fixture(file,false)
    next.db.exec('PRAGMA query_only=ON')
    assert.deepEqual((await call(next,read)).structuredContent,expected)
    assert.equal(next.count(),1)
    next.db.close()
  } finally {rmSync(path,{recursive:true,force:true})}
})
test('mismatch is never repaired or reported as success',async()=>{
  const d=fixture()
  await call(d,write)
  d.db.exec("UPDATE car_smoke_v1 SET original_text='changed'")
  for (const tool of [read,write]) assert.equal((await call(d,tool)).isError,true)
  assert.equal(d.db.prepare('SELECT original_text FROM car_smoke_v1').get().original_text,'changed')
})
test('no transport confusions or arbitrary endpoints',async()=>{
  const d=fixture()
  const payload=msg('tools/call',{name:write})
  assert.equal((await req(d,payload,'owner',{origin:'https://other.test'})).status,403)
  assert.equal((await req(d,payload,'owner',{'content-type':'text/plain'})).status,415)
  assert.equal((await rpc(d,'{')).error.code,-32700)
  assert.equal((await rpc(d,JSON.stringify(payload)+' '.repeat(17000))).error.code,-32700)
  assert.equal((await rpc(d,[payload])).error.code,-32600)
  assert.equal((await worker.fetch(new Request('https://example.test/read'))).status,404)
  assert.equal(d.count(),0)
})
test('missing binding or unavailable store fails closed',async()=>{
  for(const tool of [read,write]) assert.equal((await call(null,tool)).isError,true)
})

const raw4=original.replaceAll('-R3-','-R4-')
const hash4=createHash('sha256').update(raw4).digest('hex')
const expected4={
  schema:'car.synthetic.archive.v1',task_id:'CAR-AEM-R4-SMOKE-001',receipt_id:'CAR-AEM-R4-RECEIPT-001',
  original_text:raw4,archive_hex:Buffer.from(raw4).toString('hex').toUpperCase(),
  sha256:hash4,archive_sha256:hash4,size:Buffer.byteLength(raw4),encoding:'utf-8',
  mapping:{task_id:'CAR-AEM-R4-SMOKE-001',receipt_id:'CAR-AEM-R4-RECEIPT-001',blob_sha256:hash4},
  complete:true,inserted:false,operation:'archive_readback',scope:'synthetic_same_host_only',independent_custody:false,task_closed:false,
}
console.info('R4 receipt',hash4,expected4.size)
function migrate(d=fixture()) {
  for (const sql of r4sql.split('--> statement-breakpoint')) d.db.exec(sql)
  return d
}
const counts=d=>['outbox','archive','mapping'].map(table=>
  d.db.prepare('SELECT count(*) AS n FROM car_r4_'+table).get().n)
test('R4: one seal, separate exact readback, same-subject repeat is read-only',async()=>{
  const d=migrate()
  assert.equal((await call(d,verify)).isError,true)
  assert.deepEqual(counts(d),[0,0,0])
  assert.deepEqual((await call(d,seal)).structuredContent,{...expected4,operation:'seal',inserted:true})
  assert.equal(d.count(),0)
  d.db.exec('PRAGMA query_only=ON')
  const blob=d.db.prepare('SELECT body FROM car_r4_archive').get().body
  assert.deepEqual(Buffer.from(blob),Buffer.from(raw4))
  assert.deepEqual((await call(d,verify)).structuredContent,expected4)
  assert.deepEqual((await call(d,seal)).structuredContent,{...expected4,operation:'seal'})
  assert.deepEqual(counts(d),[1,1,1])
})
test('R4: pinned R3 record survives migration, cannot mix subjects',async()=>{
  const d=fixture()
  const old=await call(d,write)
  assert.equal(old.structuredContent.inserted,true)
  migrate(d)
  for(const tool of [verify,seal]){
    for(const who of ['other',null]) assert.equal((await call(d,tool,who)).isError,true)
    for(const args of [{subject:'owner'}, {result:'pass'}, {receipt_id:'other'}])
      assert.equal((await call(d,tool,'owner',args)).isError,true)
  }
  assert.deepEqual(counts(d),[0,0,0])
  assert.equal((await call(d,seal)).structuredContent.inserted,true)
  assert.deepEqual((await call(d,read)).structuredContent,expected)
  for(const tool of [verify,seal]){
    const denied=await call(d,tool,'other')
    assert.equal(denied.isError,true)
    assert.ok(!JSON.stringify(denied).includes(hash4))
  }
  assert.deepEqual(counts(d),[1,1,1])
})
test('R4: transaction abort at archive or mapping leaves no partial record',async()=>{
  for (const table of ['archive','mapping']) {
    const d=migrate()
    d.db.exec("CREATE TRIGGER stop BEFORE INSERT ON car_r4_"+table+" BEGIN SELECT RAISE(ABORT,'test-only'); END")
    assert.equal((await call(d,seal)).isError,true)
    assert.deepEqual(counts(d),[0,0,0])
    assert.equal((await call(d,verify)).isError,true)
  }
})
test('R4: postcommit lost reply, restart and reconcile without writing',async()=>{
  const path=mkdtempSync(join(tmpdir(),'car-r4-'))
  const file=join(path,'test.sqlite')
  try {
    const d=migrate(fixture(file))
    let calls=0
    const batch=d.batch.bind(d)
    d.batch=async args=>{calls++; await batch(args);throw Error('lost')}
    const first=await call(d,seal)
    assert.equal(first.isError,true)
    assert.equal(first.content[0].text,'HOLD_READ_ARCHIVE_ONLY')
    assert.equal(calls,1)
    d.db.close()
    const restarted=fixture(file,false)
    restarted.db.exec('PRAGMA query_only=ON')
    assert.deepEqual((await call(restarted,verify)).structuredContent,expected4)
    assert.deepEqual(counts(restarted),[1,1,1])
    restarted.db.close()
  } finally {rmSync(path,{recursive:true,force:true})}
})
test('R4: all working copies verified after transaction returns',async()=>{
  const d=migrate()
  const batch=d.batch.bind(d)
  d.batch=async args=>{
    const done=await batch(args)
    d.db.exec("UPDATE car_r4_archive SET body=X'00'")
    return done
  }
  assert.equal((await call(d,seal)).isError,true)
  assert.equal((await call(d,verify)).isError,true)
})
test('R4: damaged or incomplete bindings are never repaired',async()=>{
  for (const sql of [
    "UPDATE car_r4_outbox SET original_text='changed'",
    "UPDATE car_r4_archive SET body=X'00'",
    "UPDATE car_r4_mapping SET blob_sha256=lower(hex(zeroblob(32)))",
    "DELETE FROM car_r4_mapping",
  ]) {
    const d=migrate()
    await call(d,seal)
    d.db.exec(sql)
    const before=counts(d)
    d.batch=()=>assert.fail('unexpected write')
    for(const tool of [verify,seal]) assert.equal((await call(d,tool)).isError,true)
    assert.deepEqual(counts(d),before)
  }
})
test('R4: concurrent requests yield one effect and one mapping',async()=>{
  const d=migrate()
  const results=await Promise.all(Array.from({length:8},()=>call(d,seal)))
  assert.equal(results.filter(r=>r.structuredContent.inserted).length,1)
  assert.equal(results.every(r=>r.structuredContent.archive_sha256===hash4),true)
  assert.deepEqual(counts(d),[1,1,1])
})

test('R4 cross-store: authoritative readback transfers exact bytes once into private AEM', {
  skip: !process.env.AEM_R4_PYTHON_ROOT,
}, async()=>{
  const {spawnSync}=await import('node:child_process')
  const path=mkdtempSync(join(tmpdir(),'car-aem-r4-test-'))
  try {
    const d=fixture()
    d.db.exec(r4sql)
    assert.equal((await call(d,seal)).structuredContent.inserted,true)
    d.db.exec('PRAGMA query_only=ON')
    const {structuredContent:record}=await call(d,verify)
    assert.equal(record.inserted,false)
    const python=[
      'import json,sys',
      'from storage import Store',
      'from car_archive_to_aem import transfer',
      's=Store.create(sys.argv[1])',
      'r=json.load(sys.stdin)',
      "a=transfer(s,r,trusted_source='dot')",
      "b=transfer(s,r,trusted_source='dot')",
      "assert a['inserted'] and not b['inserted']",
      "assert b['sha256']==r['sha256'] and b['readback']=='verified_local'",
      "assert not b['task_closed'] and s.checkpoint()['generation']==1",
    ].join('\n')
    const run=spawnSync('python3',['-B','-c',python,join(path,'private-aem')],{
      cwd:process.env.AEM_R4_PYTHON_ROOT,input:JSON.stringify(record),encoding:'utf8',
      timeout:5000,
    })
    assert.equal(run.status,0,run.stderr)
    d.db.close()
  } finally {rmSync(path,{recursive:true,force:true})}
})
