'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vscode = require('vscode');

exports.run = async function () {
  const dir = name => path.join(process.env.DF_EDITOR_FIXTURE, name);
  const phase = label => fs.writeFileSync(dir('editor-phase'), label);
  const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
  async function receipt(leaf, ms) {
    const deadline = Date.now() + ms;
    while (Date.now() < deadline) {
      if (fs.existsSync(dir('writer-hold.json'))) throw new Error('COUNTED_WRITER_HOLD');
      if (fs.existsSync(dir(leaf))) {
        assert.ok(fs.statSync(dir(leaf)).size <= 256);
        const text = fs.readFileSync(dir(leaf), 'utf8');
        if (text.endsWith('\n')) return JSON.parse(text);
      }
      await sleep(25);
    }
    throw new Error('COUNTED_WRITER_RECEIPT_TIMEOUT');
  }
  const expected = {status:'LOCAL_PREVIEW_ONLY',current:'REVISION',
    intent:[{role:'goal',text:'Count synthetic cards.'},
      {role:'confirmed',text:'Keep the blue pile last.'}]};
  phase('COUNTED_TEST_ENTERED');
  assert.equal(vscode.version, '1.151.1');
  assert.equal(vscode.workspace.isTrusted, true);
  assert.equal(vscode.workspace.workspaceFolders?.length || 0, 0);
  const extension = vscode.extensions.getExtension('distillflow-ci.w09-witness');
  assert.ok(extension);
  const {ready} = await extension.activate();
  await ready;
  await vscode.commands.getCommands();
  await sleep(2000); // fixed collection materialization; no retries
  const id = 'distillflow-ci.w09-witness/df-w09-smoke';
  const token = new vscode.CancellationTokenSource();
  let outcome;
  try {
    await vscode.commands.executeCommand('workbench.mcp.startServer',
      id, {waitForLiveTools:true, errorOnUserInteraction:true});
    const tools = vscode.lm.tools.filter(t => t.name.endsWith('local_confirmed_intent_preview')
      && t.description === 'Read the fixed public W09 writer test projection.');
    assert.equal(tools.length, 1);
    assert.equal(tools[0].inputSchema?.additionalProperties, false);
    assert.deepEqual(tools[0].inputSchema?.properties, {});
    const first = await vscode.lm.invokeTool(tools[0].name, {input:{}}, token.token);
    assert.equal(first.content.length, 1);
    assert.ok(first.content[0] instanceof vscode.LanguageModelTextPart);
    assert.deepEqual(JSON.parse(first.content[0].value), expected);
    const counted = await receipt('writer-first.json', 3500);
    assert.ok(Number.isInteger(counted.native_count) && counted.native_count > 0);
    assert.deepEqual(counted, {attempts:1, frame_bytes:counted.native_count, native_count:counted.native_count,
      wrong_id_suppressed:true, wrong_ticket_suppressed:true});
    phase('COUNTED_FIRST_RECEIVED');
    // Use the official host API, then ONE genuine Stop Server. Do not call
    // cancel() as a second intervention; native observations distinguish it.
    outcome = Promise.resolve(vscode.lm.invokeTool(tools[0].name, {input:{}}, token.token))
      .then(result => ({result}), () => ({hostRejected:true}));
    assert.deepEqual(await receipt('writer-prewrite.json', 3500),
      {boundary:'ENCODED_BEFORE_WRITE', second_attempts:0});
    assert.equal(fs.existsSync(dir('writer-terminal.json')), false, 'TERMINAL_PRECEDED_STOP');
    phase('COUNTED_SECOND_PREWRITE_OBSERVED');
  } finally {
    try {
      await vscode.commands.executeCommand('workbench.mcp.stopServer', id);
    } finally {
      token.dispose();
    }
  }
  const terminal = await receipt('writer-terminal.json', 6500);
  assert.ok(['HANDLE_EOF','BROKEN_PIPE','PIPE_NOT_CONNECTED'].includes(terminal.native_eof));
  assert.ok(['EOF','EXACT_CANCEL'].includes(terminal.stopped_on));
  assert.deepEqual(terminal,{status:'STOPPED_WITH_NATIVE_EOF',native_eof:terminal.native_eof,
    stopped_on:terminal.stopped_on,attempts:1,second_attempts:0,replay:false});
  // Host may reject, return a generic error, or retain an unresolved promise.
  // In every case rely on actual child native attempt count, not Promise state.
  const second = await Promise.race([outcome, sleep(250).then(() => null)]);
  if (second?.result) {
    assert.ok(!second.result.content.some(part => typeof part.value === 'string' &&
      part.value.includes('Count synthetic cards.')));
  }
  phase('COUNTED_TERMINAL_VERIFIED');
  fs.writeFileSync(dir('editor-finished'), 'PASS\n', {flag:'wx'});
};
