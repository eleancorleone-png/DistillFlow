'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vscode = require('vscode');
exports.run = async function() {
  const phase = value => fs.writeFileSync(path.join(process.env.DF_EDITOR_FIXTURE, 'editor-phase'), value);
  phase('TEST_ENTERED');
  assert.equal(vscode.version, '1.151.1');
  assert.equal(vscode.workspace.isTrusted, true);
  assert.equal(vscode.workspace.workspaceFolders?.length || 0, 0);
  const extension = vscode.extensions.getExtension('distillflow-ci.w09-witness');
  assert.ok(extension);
  const {ready} = await extension.activate();
  await ready;
  await vscode.commands.getCommands();
  phase('PROVIDER_READY');
  // The fixed editor materializes upserted definitions on a 500ms throttle.
  // One startup grace, not a retry. A return without wire evidence still fails.
  await new Promise(resolve => setTimeout(resolve, 2000));
  const id = 'distillflow-ci.w09-witness/df-w09-smoke';
  try {
    await vscode.commands.executeCommand('workbench.mcp.startServer',
      id, {waitForLiveTools:true, errorOnUserInteraction:true});
    phase('START_RETURNED');
    const marker = path.join(process.env.DF_EDITOR_FIXTURE, 'observed.json');
    const deadline = Date.now() + 5000;
    while (!fs.existsSync(marker) && Date.now() < deadline) {
      await new Promise(resolve => setTimeout(resolve, 25));
    }
    assert.deepEqual(JSON.parse(fs.readFileSync(marker, 'utf8')),
      {initialize:true, initialized:true, list:true, schema:true});
    phase('DISCOVERY_VERIFIED');
    const matches = () => vscode.lm.tools.filter(tool =>
      tool.name.endsWith('local_confirmed_intent_preview')
      && tool.description === 'Read only a preselected synthetic current intent.'
      && JSON.stringify(tool.inputSchema?.required) === '["selector","binding"]');
    const visibility = Date.now() + 6000;
    while (matches().length === 0 && Date.now() < visibility) {
      await new Promise(resolve => setTimeout(resolve, 25));
    }
    const found = matches();
    assert.equal(found.length, 1, 'DF_EDITOR_TOOL_NOT_AVAILABLE_IN_PUBLIC_API');
    phase('TOOL_VISIBLE');
    const invoke = async (value) => {
      const source = new vscode.CancellationTokenSource();
      const cancel = setTimeout(() => source.cancel(), 10000);
      try {
        return await vscode.lm.invokeTool(found[0].name,
          {input:{selector:'a'.repeat(32), binding:value.repeat(64)}}, source.token);
      } finally {
        clearTimeout(cancel);
        source.dispose();
      }
    };
    const good = await invoke('b');
    assert.equal(good.content.length, 1);
    assert.ok(good.content[0] instanceof vscode.LanguageModelTextPart);
    assert.equal(good.content[0].value,'DF-W09-INSTALLED-GUARDED-CURRENT');
    phase('CURRENT_RETURNED');
    const stale = await invoke('c');
    assert.equal(stale.content.length, 1);
    assert.ok(stale.content[0] instanceof vscode.LanguageModelTextPart);
    assert.equal(stale.content[0].value,'LOCAL_PREVIEW_HOLD');
    const call = path.join(process.env.DF_EDITOR_FIXTURE,'call-observed.json');
    const callDeadline = Date.now() + 5000;
    while (!fs.existsSync(call) && Date.now() < callDeadline) {
      await new Promise(resolve => setTimeout(resolve, 25));
    }
    assert.deepEqual(JSON.parse(fs.readFileSync(call, 'utf8')),
      {current:true, wrong_binding_refused:true, synthetic:true, installed_product:true, native_consent:false});
    assert.equal(fs.existsSync(path.join(process.env.DF_EDITOR_FIXTURE, 'unexpected')), false);
  } finally {
    await vscode.commands.executeCommand('workbench.mcp.stopServer', id);
  }
  phase('RECEIPT_VERIFIED');
  fs.writeFileSync(path.join(process.env.DF_EDITOR_FIXTURE, 'editor-finished'), 'PASS\n', {flag:'wx'});
};
