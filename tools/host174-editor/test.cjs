'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vscode=require('vscode');
const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms));
exports.run=async function(){
  const dir=name=>path.join(process.env.DF_EDITOR_FIXTURE,name);
  async function read(name,cap,ms){
    const until=Date.now()+ms;
    while(Date.now()<until){
      if(fs.existsSync(dir(name))){
        const object=fs.lstatSync(dir(name));
        assert.ok(object.isFile()&&!object.isSymbolicLink()&&object.size<=cap);
        const text=fs.readFileSync(dir(name),'utf8');
        if(text.endsWith('\n')) return JSON.parse(text);
      }
      await wait(25);
    }
    throw Error('DF174_OBSERVATION_TIMEOUT');
  }
  assert.equal(vscode.version,'1.151.1');
  assert.equal(vscode.workspace.isTrusted,true);
  assert.equal(vscode.workspace.workspaceFolders?.length||0,0);
  const ext=vscode.extensions.getExtension('distillflow-ci.w09-witness');
  assert.ok(ext);
  const {ready}=await ext.activate();
  await ready;
  await vscode.commands.getCommands();
  await wait(2000);
  const id='distillflow-ci.w09-witness/df-w09-smoke';
  const token=new vscode.CancellationTokenSource();
  try{
    await vscode.commands.executeCommand('workbench.mcp.startServer',id,{waitForLiveTools:true,errorOnUserInteraction:true});
    assert.deepEqual(await read('empty-tools.json',64,10000),{empty:true});
    fs.writeFileSync(dir('host-discovery-observed'),'OBSERVED\n',{flag:'wx'});
    const deadline=Date.now()+8000;
    const match=()=>vscode.lm.tools.filter(t=>t.name.endsWith('local_confirmed_intent_preview')
                  && t.description==='Read the single retained intent confirmed for this local session.');
    while(!match().length&&Date.now()<deadline) await wait(25);
    const tools=match();
    assert.equal(tools.length,1);
    assert.equal(tools[0].inputSchema?.additionalProperties,false);
    assert.deepEqual(tools[0].inputSchema?.properties,{});
    const result=await vscode.lm.invokeTool(tools[0].name,{input:{}},token.token);
    assert.equal(result.content.length,1);
    assert.ok(result.content[0] instanceof vscode.LanguageModelTextPart);
    assert.deepEqual(JSON.parse(result.content[0].value),{
      status:'LOCAL_PREVIEW_ONLY',current:'REVISION',draft_status:'UNSENT',
      intent:[{role:'goal',text:'Count synthetic lantern tags.'},
              {role:'confirmed',text:'Keep the north stack first.'},
              {role:'confirmed',text:'Keep the west stack last.'}]
    });
  }finally{
    try{await vscode.commands.executeCommand('workbench.mcp.stopServer',id);}
    finally{token.dispose();}
  }
  const receipt=await read('writer-receipt.json',1024,6500);
  assert.equal(receipt.status,'PASS');
  assert.equal(receipt.attempts,1);
  assert.equal(receipt.request_bound,true);
  assert.equal(receipt.wrong_pin_empty,true);
  assert.equal(receipt.eof,true);
  assert.equal(receipt.read_completed,true);
  assert.ok(Number.isInteger(receipt.bytes)&&receipt.bytes>0&&receipt.bytes<=16384);
  assert.deepEqual(await read('owner-exit.json',256,4500),{exit:0,forced:false});
  fs.writeFileSync(dir('editor-finished'),'PASS\n',{flag:'wx'});
};

