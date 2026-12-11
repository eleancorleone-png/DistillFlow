'use strict';
// Offline P2 research aid. Evidence inputs must come from a trusted readback and operator report.
// This code does not authenticate the provenance of its inputs and cannot authorize production.
const SURFACES = ['android_app','web','windows_desktop'];
const uuid = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/;
const hash = /^[0-9a-f]{64}$/;
function assess(reports, probeVersion) {
  if (!Array.isArray(reports) || !hash.test(probeVersion)) throw new Error('invalid evidence envelope');
  const bySurface = Object.fromEntries(SURFACES.map(s => [s,[]]));
  const taskCounts = new Map();
  for (const row of reports) {
    if (!row || !Object.hasOwn(bySurface,row.surface)) throw new Error('unexpected surface');
    bySurface[row.surface].push(row);
    if (typeof row.taskId === 'string') taskCounts.set(row.taskId, (taskCounts.get(row.taskId)||0)+1);
  }
  const results = SURFACES.map(surface => {
    const found = bySurface[surface];
    let reason = '';
    if (found.length === 0) reason = 'not_run';
    else if (found.length !== 1) reason = 'ambiguous_evidence';
    else {
      const r = found[0];
      if (r.launchSource !== surface || r.chatMode !== 'ordinary_chat') reason = 'wrong_launch_path';
      else if (r.probeVersion !== probeVersion) reason = 'probe_version_unpinned_or_mismatched';
      else if (r.initialStarts !== 1 || r.extraConfirmations !== 0) reason = 'not_one_start';
      else if (!uuid.test(r.taskId) || !hash.test(r.reportedSha256) ||
        r.readbackTaskId !== r.taskId || r.readbackSha256 !== r.reportedSha256 ||
        r.independentReadback !== true || r.exactMatchingRows !== 1 || r.readbackComplete !== true)
        reason = 'unverified_receipt';
      else if (taskCounts.get(r.taskId) !== 1) reason = 'reused_task_id';
      else reason = 'bounded_pass';
    }
    return {surface, verdict:reason};
  });
  return {results, passed:results.filter(r=>r.verdict==='bounded_pass').length,
    threeSurfaceGate:results.every(r=>r.verdict==='bounded_pass'), formalAcceptance:false,
    productionAuthorization:false};
}
if (typeof module!=='undefined') module.exports={assess};
