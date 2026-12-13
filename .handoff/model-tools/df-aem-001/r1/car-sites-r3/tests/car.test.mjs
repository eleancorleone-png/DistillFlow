import {test} from 'node:test'
import assert from 'node:assert/strict'
import {DatabaseSync} from 'node:sqlite'
import {createHash} from 'node:crypto'
import {readFileSync,mkdtempSync,rmSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import worker from '../dist/server/index.js'

const schema = readFileSync(new URL('../dist/drizzle/0000_single_event.sql',import.meta.url),'utf8')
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
  assert.deepEqual(list.result.tools.map(t=>[t.name,t.annotations.readOnlyHint,t.inputSchema.additionalProperties]),[[write,false,false],[read,true,false]])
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
