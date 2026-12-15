// Post-verification adapter, never an issuer or a grant. Commissioned ports
// supply the independently reconstructed carrier and E1->E2 scope mapping.
// No claim that the E1 scope and E2 enrollment use interchangeable digests.
'use strict';
const {joinQ03File} = require('../../.handoff/checkpoints/DF6-W07-Q03-FILE-SPRINT-R1/authority/e1_verified_endpoint_join.cjs');

function comparePositive(plan, references, ports, expected, carrier) {
  try {
    // expected is supplied separately by the admitted owner, not copied from
    // the borrower; it binds the E1 attempt to the returned positive pins.
    const fields = ['lane','enrollment','scope','attempt','generation'];
    const frozen = Object.freeze({...plan});
    if (typeof carrier !== 'string' || expected.carrier !== carrier ||
        !fields.every(k => expected[k] === frozen[k]) ||
        !/^DF\.W07\.Q03\.FILE\.POSITIVE\.R15:[0-9a-f]{520}$/.test(carrier))
      return false;
    const payload = carrier.slice(carrier.indexOf(':')+1);
    if (payload.startsWith('00000000') ||
        payload.slice(8).match(/.{64}/g).some(x => /^0+$/.test(x)) ||
        payload.slice(8,72)!==expected.scopePin || payload.slice(72,136)!==frozen.attempt ||
        payload.slice(136,200)!==frozen.generation)
      return false;
    return joinQ03File(frozen, references, ports).joinConsistent === true;
  } catch { return false; }
}

module.exports = {comparePositive};
