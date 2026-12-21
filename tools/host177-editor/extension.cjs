'use strict';
const path=require('node:path');
const vscode=require('vscode');
exports.activate=function(context) {
  const caller=process.env.DF_EDITOR_FIXTURE;
  const python=process.env.DF_EDITOR_PYTHON;
  if (!path.isAbsolute(caller||'') || path.basename(caller)!=='caller' ||
      !path.isAbsolute(python||'') || !vscode.workspace.isTrusted ||
      vscode.workspace.workspaceFolders?.length) throw Error('DF177_HOST_SCOPE');
  let resolved;
  const ready=new Promise(resolve=>{resolved=resolve;});
  context.subscriptions.push(vscode.lm.registerMcpServerDefinitionProvider('w09-witness',{
    provideMcpServerDefinitions:()=>{
      const child=path.resolve(caller,'..','..','..','inputs','host177_bridge.py');
      const launch=new vscode.McpStdioServerDefinition('df-w09-smoke',python,
        ['-I','-B','-S',child],{},'one-shot-synthetic-177');
      launch.cwd=vscode.Uri.file(caller);
      setImmediate(resolved);
      return [launch];
    }
  }));
  return {ready};
};

