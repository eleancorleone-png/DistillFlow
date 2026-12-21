'use strict';
const path = require('node:path');
const vscode = require('vscode');
exports.activate = function(context) {
  const caller = process.env.DF_EDITOR_FIXTURE;
  const python = process.env.DF_EDITOR_PYTHON;
  if (!path.isAbsolute(caller || '') || path.basename(caller) !== 'caller'
      || !path.isAbsolute(python || '') || !vscode.workspace.isTrusted
      || vscode.workspace.workspaceFolders?.length) {
    throw Error('DF_EDITOR_SCOPE');
  }
  let provided;
  const ready = new Promise(resolve => { provided = resolve; });
  context.subscriptions.push(vscode.lm.registerMcpServerDefinitionProvider('w09-witness', {
    provideMcpServerDefinitions: () => {
      const def = new vscode.McpStdioServerDefinition('df-w09-smoke', python,
        ['-I', '-B', '-S', path.join(caller,'installed_read_launcher.py')], {}, 'installed-fixture-v1');
      def.cwd = vscode.Uri.file(caller);
      setImmediate(provided);
      return [def];
    }
  }));
  return {ready};
};
