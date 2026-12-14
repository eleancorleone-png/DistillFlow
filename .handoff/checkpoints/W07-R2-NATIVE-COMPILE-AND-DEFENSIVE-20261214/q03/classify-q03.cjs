"use strict";
// Read-only Q03 receipt classification. Never controls ETW and never grants admission.
// Identity, exact expected mode and terminal evidence are supplied by the caller;
// a successful classification does not independently authenticate those inputs.
function classifyQ03(r) {
  const hold = (reason, stopEffect = "unverified") =>
    ({state:"HOLD", reason, stopEffect, delta:null, automaticStopRetry:false});
  const uint = x => Number.isInteger(x) && x >= 0 && x <= 0xffffffff;
  const name = r?.lane === "FILE" ? "LogBuffersLost" :
    r?.lane === "RT" ? "RealTimeBuffersLost" : null;
  if (!name || !r.stop) return hold("MISSING_LANE_OR_STOP");
  if (r.stop.status === 234) return hold("STOP_STATS_INCOMPLETE", "stopped_without_complete_output");
  if (r.stop.status === 2402) return hold("STOP_IN_PROGRESS", "reported_stopping");
  if (r.stop.status !== 0) return hold("STOP_NOT_CONFIRMED");
  const effect = "reported_stopped";
  if (!r.begin || r.begin.status !== 0 || typeof r.generation !== "string" || !r.generation.trim() ||
      r.begin.generation !== r.generation || r.stop.generation !== r.generation)
    return hold("GENERATION_OR_BASELINE_UNVERIFIED", effect);
  if (!uint(r.expectedMode) || r.begin.mode !== r.expectedMode || r.stop.mode !== r.expectedMode)
    return hold("EXACT_MODE_MISMATCH", effect);
  const diagnosticMode = r.lane === "RT" && [0x400100, 0x800100].includes(r.expectedMode);
  const frozenLaneMode = r.lane === "RT" ? r.expectedMode === 0x100 : [0x1, 0x20801].includes(r.expectedMode);
  if (!frozenLaneMode && !diagnosticMode) return hold("LANE_MODE_INCOMPATIBLE", effect);
  if (!uint(r.begin[name]) || !uint(r.stop[name])) return hold("REQUIRED_COUNTER_ABSENT_OR_INVALID", effect);
  if (r.stop[name] < r.begin[name]) return hold("COUNTER_REGRESSED_NO_WRAP_INFERENCE", effect);
  if (r.lane === "FILE" && r.originalHeldSealed !== true) return hold("ORIGINAL_FILE_NOT_CONFIRMED", effect);
  if (r.lane === "RT" && r.naturalDrain !== true) return hold("RT_DRAIN_NOT_CONFIRMED", effect);
  const delta = r.stop[name] - r.begin[name];
  // The bound must be independently established for this exact observation window.
  if (!uint(r.maxPossibleLoss) || delta > r.maxPossibleLoss)
    return hold("WRAP_OR_WINDOW_BOUND_UNVERIFIED", effect);
  return {state:delta === 0 ? "ZERO_DELTA" : "POSITIVE_DELTA", scope:"SNAPSHOT_PAIR_ONLY", modeBoundary:diagnosticMode ? "DIAGNOSTIC_ONLY" : "FROZEN_LANE_MODE", counter:name, delta, stopEffect:effect,
    automaticStopRetry:false, qualification:false};
}
module.exports = {classifyQ03};
