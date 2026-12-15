// Post-verification adapter, never an issuer or a grant. Commissioned ports
// supply the independently reconstructed carrier and E1->E2 scope mapping.
// No claim that the E1 scope and E2 enrollment use interchangeable digests.
'use strict';
const {joinQ03File} = require('../../.handoff/checkpoints/DF6-W07-Q03-FILE-SPRINT-R1/authority/e1_verified_endpoint_join.cjs');

function comparePositive(plan, references, ports, expected, carrier) {
  try {
    // expected is supplied separately by the admitted owner, not copied from
    // the borrower; it binds the E1 attempt to the returned positive pins.
    // Preserve the admitted E1 installation, roles and live cut too: two
    // otherwise internally consistent plans can share the five run labels.
    const fields = ['lane','host','boot','contract','candidate','manifest',
      'enrollment','trustPin','issuer','controller','observer','custodian',
      'revoker','attempt','generation','scope','rootVolume','rootObject',
      'resource','cleanup','head','epoch','independencePolicy',
      'rootGeneration','aclEpoch','expires','ordinal'];
    const frozen = Object.freeze({...plan});
    const retained = Object.freeze({...expected});
    if (typeof carrier !== 'string' || retained.carrier !== carrier ||
        !fields.every(k => Object.hasOwn(retained,k) && retained[k] === frozen[k]) ||
        !/^DF\.W07\.Q03\.FILE\.POSITIVE\.R15:[0-9a-f]{520}$/.test(carrier))
      return false;
    const payload = carrier.slice(carrier.indexOf(':')+1);
    if (payload.startsWith('00000000') ||
        payload.slice(8).match(/.{64}/g).some(x => /^0+$/.test(x)) ||
        payload.slice(8,72)!==retained.scopePin || payload.slice(72,136)!==frozen.attempt ||
        payload.slice(136,200)!==frozen.generation)
      return false;
    return joinQ03File(frozen, references, ports).joinConsistent === true;
  } catch { return false; }
}

module.exports = {comparePositive};
