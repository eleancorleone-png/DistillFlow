'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vscode = require('vscode');

exports.run = async function () {
  const fixture = process.env.DF_EDITOR_FIXTURE; // fixed synthetic caller root in inherited test profile
  const dir = (name) => path.join(fixture, name);
  const phase = (name) => fs.writeFileSync(dir('editor-phase'), name);
  const waitForReceipt = async (leaf, timeoutMs) => {
    const deadline = Date.now() + timeoutMs;
    while (Date.now() < deadline) {
      if (fs.existsSync(dir('raw-hold.json'))) throw new Error('RAW_TERMINAL_HOLD');
      if (fs.existsSync(dir(leaf))) {
        const size = fs.statSync(dir(leaf)).size;
        if (size > 192) throw new Error('RAW_RECEIPT_SIZE');
        const parsed = fs.readFileSync(dir(leaf), 'utf8');
        if (parsed.endsWith('\n')) return JSON.parse(parsed);
      }
      await new Promise(resolve => setTimeout(resolve, 25));
    }
    throw new Error('RAW_RECEIPT_TIMED_OUT');
  };
  phase('RAW_TEST_ENTERED');
  assert.equal(vscode.version, '1.151.1');
  assert.equal(vscode.workspace.isTrusted, true);
  assert.equal(vscode.workspace.workspaceFolders?.length || 0, 0);
  const extension = vscode.extensions.getExtension('distillflow-ci.w09-witness');
  assert.ok(extension);
  const {ready} = await extension.activate();
  await ready;
  await vscode.commands.getCommands();
  // Exact host materializes contributions on a 500ms throttle. One startup,
  // never a repeat. Extension uses no invokeTool or model API.
  await new Promise(resolve => setTimeout(resolve, 2000));
  const id = 'distillflow-ci.w09-witness/df-w09-smoke';
  try {
    await vscode.commands.executeCommand('workbench.mcp.startServer',
      id, {waitForLiveTools:true, errorOnUserInteraction:true});
    assert.deepEqual(await waitForReceipt('raw-ready.json', 3500),
      {empty_tools:true, post_list_empty_read:true});
    assert.equal(fs.existsSync(dir('raw-terminal.json')), false, 'EOF_PRECEDED_TEST_STOP');
    phase('RAW_EMPTY_LIST_AND_IDLE_CONFIRMED');
  } finally {
    await vscode.commands.executeCommand('workbench.mcp.stopServer', id);
  }
  phase('RAW_TEST_STOP_RETURNED');
  const terminal = await waitForReceipt('raw-terminal.json', 6500);
  assert.ok(['HANDLE_EOF', 'BROKEN_PIPE', 'PIPE_NOT_CONNECTED'].includes(terminal.code));
  assert.deepEqual(terminal, {terminal:'NATIVE_EOF', code:terminal.code,
    empty_not_eof:true, stdout_after_eof:false});
  phase('RAW_NATIVE_TERMINAL_VERIFIED');
  fs.writeFileSync(dir('editor-finished'), 'PASS\n', {flag:'wx'});
};
