// CAR-L2-WITNESS-JOIN-001; pure preflight. No I/O, credentials, signing, or launch.
const KEYS=["project","build","plan","slot","attempt","public_marker"];
const hash=x=>typeof x==="string"&&x.length===64&&/^[0-9a-f]{64}$/.test(x);
// Canonical opaque IDs only: no spaces, controls or Unicode lookalikes.
const str=x=>typeof x==="string"&&x.length<=256&&/^[A-Za-z0-9]/.test(x)&&!/[^A-Za-z0-9._:/-]/.test(x);
const count=x=>Number.isSafeInteger(x)&&x>=0;
const aObj=x=>x!==null&&typeof x==="object"&&!Array.isArray(x);
const bind=x=>aObj(x)&&Object.keys(x).length===KEYS.length&&KEYS.every(k=>Object.hasOwn(x,k)&&(k==="build"||k==="plan"?hash(x[k]):str(x[k])));
const matches=(a,b)=>bind(a)&&bind(b)&&KEYS.every(k=>a[k]===b[k]);
function evaluate(packet){
 if(!aObj(packet)) return {decision:"HOLD",reasons:["malformed_packet"],launch_allowed:false,formal_acceptance:false};
 const {frozen,ui,reader}=packet;
 const reasons=[];
 if(!bind(frozen)) reasons.push("invalid_frozen_binding");
 if(!aObj(ui)||!matches(frozen,ui.binding)||ui.surface!=="ordinary_web"||
   ui.source!=="independent_continuous_observer"||ui.same_tab!==true||
   ui.lost_visibility!==false||ui.seen_prestart!==true||ui.seen_terminal!==true||
   ui.send_count!==1||ui.extra_confirmation_count!==0||ui.relay_count!==0||ui.retry_count!==0||
   ui.observation_complete!==true||ui.attempt_unknown!==false||ui.stop_reason!==null||
   !hash(ui.terminal_receipt_sha256)) reasons.push("ui_gate");
 if(!aObj(reader)||!matches(frozen,reader.binding)||
   reader.authority_source!=="scoped_original_ledger"||reader.distinct_from_writer!==true||
   reader.read_only_verified!==true||reader.scope_checks_verified!==true||
   reader.current_epoch_verified!==true||reader.single_snapshot!==true||
   reader.complete!==true||reader.projected!==false||reader.omitted_count!==0||
   reader.receipt_count!==1||reader.effect_count!==1||reader.raw_bytes_verified!==true||
   !count(reader.raw_byte_length)||reader.raw_byte_length===0||!hash(reader.receipt_sha256)||
   !str(reader.snapshot_id)||!str(reader.row_id)) reasons.push("reader_gate");
 if(aObj(ui)&&aObj(reader)&&ui.terminal_receipt_sha256!==reader.receipt_sha256)
   reasons.push("cross_leg_digest_mismatch");
 return {decision:reasons.length?"HOLD":"shape_valid_requires_external_evidence_authentication",
   reasons,launch_allowed:false,formal_acceptance:false};
}
if(typeof module!=="undefined")module.exports={evaluate};
