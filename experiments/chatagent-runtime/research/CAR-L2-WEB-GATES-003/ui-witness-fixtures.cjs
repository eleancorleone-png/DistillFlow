'use strict';
// Deterministic constructed event feeds only: no screen capture, user data or live authority.
const assert=require('node:assert/strict');
const slot='synthetic-slot-1', tab='synthetic-tab-1', attempt='synthetic-attempt-1';
const events=Object.freeze([
 {type:'capture-start',seq:1,tab,mode:'ordinary-web',attempt},
 {type:'owner-send',seq:2,tab,attempt},
 {type:'authority-commit',seq:3,tab,attempt,slot,receipt:'synthetic-postcommit-receipt'},
 {type:'terminal',seq:4,tab,attempt,receipt:'synthetic-postcommit-receipt'},
 {type:'capture-end',seq:5,tab,attempt}
]);
const observer=Object.freeze({attempt,slot,receipt:'synthetic-postcommit-receipt',effectCount:1,complete:true,source:'independent-fixture-only'});
function assess(feed, read){
 if(!Array.isArray(feed)||!feed.length||feed.some((e,i)=>!e||e.seq!==i+1||e.tab!==tab||e.attempt!==attempt))return 'HOLD_CAPTURE_CHAIN';
 if(feed.some(x=>['popup','relay','switch','recording-gap','extra-gesture'].includes(x.type)))return 'HOLD_INTERACTION';
 if(feed.map(x=>x.type).join(',')!=='capture-start,owner-send,authority-commit,terminal,capture-end'||feed[0].mode!=='ordinary-web')return 'HOLD_CAPTURE_CHAIN';
 const c=feed[2],t=feed[3];
 if(!c.receipt||c.receipt!==t.receipt||c.slot!==slot)return 'HOLD_TERMINAL_BINDING';
 if(!read||read.source!=='independent-fixture-only'||read.complete!==true||read.attempt!==attempt||
    read.slot!==slot||read.receipt!==c.receipt||read.effectCount!==1)return 'HOLD_INDEPENDENT_READBACK';
 return 'SYNTHETIC_ONLY_MATCH';
}
function withEvent(typ){return [...events.slice(0,2),{type:typ,tab,attempt},...events.slice(2)].map((e,i)=>({...e,seq:i+1}));}
const cases=[
 ['clean synthetic trace',events,observer,'SYNTHETIC_ONLY_MATCH'],
 ['popup needs second action',withEvent('popup'),observer,'HOLD_INTERACTION'],
 ['owner gesture after start',withEvent('extra-gesture'),observer,'HOLD_INTERACTION'],
 ['switch session in capture',withEvent('switch'),observer,'HOLD_INTERACTION'],
 ['recording gap',withEvent('recording-gap'),observer,'HOLD_INTERACTION'],
 ['invalid partial sequence',events.filter(x=>x.seq!==3),observer,'HOLD_CAPTURE_CHAIN'],
 ['wrong tab at terminal',events.map(x=>x.type==='terminal'?{...x,tab:'other-tab'}:x),observer,'HOLD_CAPTURE_CHAIN'],
 ['wrong receipt visible',events.map(x=>x.type==='terminal'?{...x,receipt:'other'}:x),observer,'HOLD_TERMINAL_BINDING'],
 ['same clip only owner report',events,{...observer,source:'owner-report'},'HOLD_INDEPENDENT_READBACK'],
 ['receipt count insufficient',events,{...observer,effectCount:undefined},'HOLD_INDEPENDENT_READBACK'],
 ['unknown round trip instead of final',events.slice(0,3),observer,'HOLD_CAPTURE_CHAIN']
];
const results=cases.map(([id,input,read,expected])=>{
 const got=assess(input,read);assert.equal(got,expected,id);return {id,status:got};
});
console.log(JSON.stringify({fixture_scope_only:true,live_ui_observed:false,formal_acceptance:false,passed:results.length,results},null,2));
