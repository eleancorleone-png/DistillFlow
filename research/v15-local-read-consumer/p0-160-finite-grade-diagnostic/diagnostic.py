"""Host-owned bounded trace labels. Not candidate assertions, no raw exceptions."""
STAGES=frozenset(("TRACE_INIT","CHECKPOINT","PRE_INSPECT","STEP_BEGIN","REQUEST_VALIDATION","BEFORE_SNAPSHOT","CANDIDATE_TRANSPORT","AFTER_SNAPSHOT","PAYLOAD_BINDING","ORACLE_BEGIN","ORACLE_PAYLOAD_VALIDATION","ORACLE_INSPECT","ORACLE_TRANSPORT","ORACLE_RESPONSE","CASE_RECORDED","CASE_RESPONSE_METADATA"))
class TraceMarker:
    def __init__(self):self.last=None;self.active=None;self.recorded=0
    def mark(self,stage):
        if stage not in STAGES:raise ValueError("HOLD_UNKNOWN_TRACE_STAGE")
        self.last=stage
    def begin_case(self,ordinal):
        if type(ordinal)is not int or not 1<=ordinal<=32 or ordinal!=self.recorded+1 or self.active is not None:raise ValueError("HOLD_TRACE_ORDINAL")
        self.active=ordinal;self.mark("PRE_INSPECT")
    def record_case(self):
        if self.active!=self.recorded+1:raise ValueError("HOLD_TRACE_ORDINAL")
        self.recorded+=1;self.mark("CASE_RECORDED")
    def end_case(self):
        if self.active!=self.recorded:raise ValueError("HOLD_TRACE_ORDINAL")
        self.active=None
    def snapshot(self):
        return dict(schema="DF-GRADE-TRACE-DIAGNOSTIC/1",last_attempted_stage=self.last,active_case_ordinal=self.active,cases_recorded=self.recorded,stage_is_completion_proof=False)
