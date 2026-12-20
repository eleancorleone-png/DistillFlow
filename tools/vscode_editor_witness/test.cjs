'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vscode = require('vscode');
exports.run = async function() {
  assert.equal(vscode.version, '1.151.1');
  assert.equal(vscode.workspace.isTrusted, true);
  assert.equal(vscode.workspace.workspaceFolders?.length || 0, 0);
  const extension = vscode.extensions.getExtension('distillflow-ci.w09-witness');
  assert.ok(extension);
  const {ready} = await extension.activate();
  await ready;
  await vscode.commands.getCommands();
  const id = 'distillflow-ci.w09-witness/df-w09-smoke';
  try {
    await vscode.commands.executeCommand('workbench.mcp.startServer',
      id, {waitForLiveTools:true, errorOnUserInteraction:true});
    const marker = path.join(process.env.DF_EDITOR_FIXTURE, 'observed.json');
    const deadline = Date.now() + 5000;
    while (!fs.existsSync(marker) && Date.now() < deadline) {
      await new Promise(resolve => setTimeout(resolve, 25));
    }
    assert.deepEqual(JSON.parse(fs.readFileSync(marker, 'utf8')),
      {initialize:true, initialized:true, list:true, schema:true});
    assert.equal(fs.existsSync(path.join(process.env.DF_EDITOR_FIXTURE, 'unexpected')), false);
  } finally {
    await vscode.commands.executeCommand('workbench.mcp.stopServer', id);
  }
  fs.writeFileSync(path.join(process.env.DF_EDITOR_FIXTURE, 'editor-finished'), 'PASS\n', {flag:'wx'});
};
