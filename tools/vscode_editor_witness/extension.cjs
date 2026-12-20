'use strict';
const path = require('node:path');
const vscode = require('vscode');
const label = 'df-w09-smoke';
exports.activate = function(context) {
  const stage = process.env.DF_EDITOR_FIXTURE;
  const python = process.env.DF_EDITOR_PYTHON;
  if (!path.isAbsolute(stage || '') || !path.isAbsolute(python || '')
      || !vscode.workspace.isTrusted || vscode.workspace.workspaceFolders?.length) {
    throw Error('DF_EDITOR_SCOPE');
  }
  let provided;
  const ready = new Promise(resolve => { provided = resolve; });
  context.subscriptions.push(vscode.lm.registerMcpServerDefinitionProvider('w09-witness', {
    provideMcpServerDefinitions: () => {
      const def = new vscode.McpStdioServerDefinition(
        label, python, ['-I', '-B', '-S', path.join(__dirname,'witness.py'), stage],
        {}, 'fixture-v1');
      def.cwd = vscode.Uri.file(stage);
      setImmediate(provided);
      return [def];
    }
  }));
  return {ready};
};
