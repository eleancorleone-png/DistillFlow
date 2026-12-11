const fs=require('fs'),vm=require('vm'),crypto=require('crypto');
const code=fs.readFileSync(process.argv[2],'utf8');
const context=vm.createContext(Object.create(null),{codeGeneration:{strings:false,wasm:false}});
const r=vm.runInContext(code+'\nrunBatchCandidateR2()',context,{timeout:1000});
fs.writeFileSync(process.argv[3],JSON.stringify(r,null,2));
console.log(JSON.stringify({runtime:process.version,code_sha256:crypto.createHash('sha256').update(code,'utf8').digest('hex'),cases:r.case_count,simulations:r.simulation_count,acceptance_passed:r.acceptance_cases_passed,diagnostics_confirmed:r.diagnostics_confirmed,failures:r.results.filter(x=>!x.pass).map(x=>x.id)}));
