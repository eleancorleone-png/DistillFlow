const {evaluate}=require("./gate.cjs");
const h=c=>c.repeat(64);
const make=()=>{const frozen={project:"CAR",build:h("a"),plan:h("b"),slot:"fixture-slot",attempt:"fixture-attempt",public_marker:"nonsecret-correlation"};
return {frozen,ui:{binding:{...frozen},surface:"ordinary_web",source:"independent_continuous_observer",same_tab:true,lost_visibility:false,seen_prestart:true,seen_terminal:true,send_count:1,extra_confirmation_count:0,relay_count:0,retry_count:0,observation_complete:true,attempt_unknown:false,stop_reason:null,terminal_receipt_sha256:h("c")},
reader:{binding:{...frozen},authority_source:"scoped_original_ledger",distinct_from_writer:true,read_only_verified:true,scope_checks_verified:true,current_epoch_verified:true,single_snapshot:true,complete:true,projected:false,omitted_count:0,receipt_count:1,effect_count:1,raw_bytes_verified:true,raw_byte_length:18,receipt_sha256:h("c"),snapshot_id:"snap-1",row_id:"row-1"}}};
const probes=[
["matching_fixture",()=>{},null],
["wrong_build",x=>x.reader.binding.build=h("d"),"reader_gate"],
["wrong_attempt",x=>x.ui.binding.attempt="other","ui_gate"],
["wrong_plan",x=>x.reader.binding.plan=h("d"),"reader_gate"],
["wrong_marker",x=>x.ui.binding.public_marker="other","ui_gate"],
["historical_transcript",x=>x.ui.source="saved_transcript","ui_gate"],
["display_gap",x=>x.ui.lost_visibility=true,"ui_gate"],
["wrong_surface",x=>x.ui.surface="cloud_work","ui_gate"],
["extra_prompt",x=>x.ui.extra_confirmation_count=1,"ui_gate"],
["second_send",x=>x.ui.send_count=2,"ui_gate"],
["relay",x=>x.ui.relay_count=1,"ui_gate"],
["retry",x=>x.ui.retry_count=1,"ui_gate"],
["late_unknown",x=>x.ui.attempt_unknown=true,"ui_gate"],
["missing_terminal",x=>x.ui.seen_terminal=false,"ui_gate"],
["unauthorized_reader",x=>x.reader.distinct_from_writer=false,"reader_gate"],
["wrong_scope_probe",x=>x.reader.scope_checks_verified=false,"reader_gate"],
["revoked",x=>x.reader.current_epoch_verified=false,"reader_gate"],
["projected",x=>x.reader.projected=true,"reader_gate"],
["pagination",x=>x.reader.omitted_count=1,"reader_gate"],
["mixed_snapshots",x=>x.reader.single_snapshot=false,"reader_gate"],
["dup_effect",x=>x.reader.effect_count=2,"reader_gate"],
["dup_receipt",x=>x.reader.receipt_count=2,"reader_gate"],
["same_hash_without_raw",x=>x.reader.raw_bytes_verified=false,"reader_gate"],
["empty_original",x=>x.reader.raw_byte_length=0,"reader_gate"],
["digest_mismatch",x=>x.reader.receipt_sha256=h("d"),"cross_leg_digest_mismatch"],
["missing_reader",x=>delete x.reader,"reader_gate"],
["no_frozen_binding",x=>delete x.frozen,"invalid_frozen_binding"],
["wrong_project",x=>x.reader.binding.project="other","reader_gate"],
["wrong_slot",x=>x.reader.binding.slot="other","reader_gate"],
["mutable_source",x=>x.reader.authority_source="writer_projection","reader_gate"],
["late_stop_signal",x=>x.ui.stop_reason="disconnect_after_terminal","ui_gate"],
["blank_matched_bindings",x=>{for(const b of [x.frozen,x.ui.binding,x.reader.binding])Object.assign(b,{slot:" ",attempt:"\\t",public_marker:"\\n"});},"invalid_frozen_binding"],
["blank_control_source_refs",x=>{x.reader.row_id=" ";x.reader.snapshot_id="\\n";},"reader_gate"],
["unicode_lookalike_slot",x=>{for(const b of [x.frozen,x.ui.binding,x.reader.binding])b.slot="ѕlot-1";},"invalid_frozen_binding"],
["trailing_newline_source_ref",x=>x.reader.row_id="row-1\n","reader_gate"],
["trailing_newline_digest",x=>{x.reader.receipt_sha256+="\n";x.ui.terminal_receipt_sha256+="\n";},"reader_gate"]];
function run(evaluate){return probes.map(([name,edit,reason])=>{const x=make();edit(x);const r=evaluate(x);return {name,pass:r.launch_allowed===false&&r.formal_acceptance===false&&(reason?r.decision==="HOLD"&&r.reasons.includes(reason):r.decision==="shape_valid_requires_external_evidence_authentication"&&r.reasons.length===0)};});}

function all(evaluate){const out=run(evaluate);for(const x of [null,undefined,[],42]){const r=evaluate(x);out.push({name:"malformed_"+String(x),pass:r.reasons.includes("malformed_packet")&&r.launch_allowed===false&&r.formal_acceptance===false});}return out;}

const results=all(evaluate);console.log(JSON.stringify(results,null,2));if(results.some(x=>!x.pass))process.exitCode=1;
