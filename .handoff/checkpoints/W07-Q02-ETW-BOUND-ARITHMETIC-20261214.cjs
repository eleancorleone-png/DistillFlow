'use strict';
// Finite synthetic arithmetic only; no file access, capture, or authorization.
function envelope(bytes,n,other,aggregate,cap) {
  if (![bytes,n,other,aggregate,cap].every(Number.isSafeInteger) ||
      bytes<=0 || n<=0 || other<0 || aggregate<=0 || cap<=0)
    return 'UNKNOWN';
  const extent=BigInt(bytes)*BigInt(n)+BigInt(other);
  if(n>256 || extent>2097152n) return 'F0_NOT_GUARANTEED';
  if(BigInt(aggregate)<extent || aggregate>cap) return 'AGGREGATE_UNPROVEN';
  return 'ARITHMETIC_ONLY';
}
const cases=[[65536,32,0,2097152,2097152],[65536,32,1,2097153,2097153],
[65536,31,65536,2097153,2097152],[8192,257,0,2105344,2105344],
[65536,31,0,null,2097152],[65536,31,0,1,2097152],
[null,32,0,2097152,2097152],[65536,31,65536,2097152,null]];
const outcomes=cases.map(x=>envelope(...x));
if(outcomes.join()!=='ARITHMETIC_ONLY,F0_NOT_GUARANTEED,AGGREGATE_UNPROVEN,F0_NOT_GUARANTEED,UNKNOWN,AGGREGATE_UNPROVEN,UNKNOWN,UNKNOWN')throw Error('matrix');
console.log(JSON.stringify({checks:cases.length,outcomes,capture_allowed:false,evidence_scope:'synthetic arithmetic'}));
