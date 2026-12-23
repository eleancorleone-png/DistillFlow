"""Narrow exact DeepSeek Pro hourly service-consumption reconciliation.
Owner-selected official-format ZIP plus separately verified runtime meter.
Never returns account/key/project identifiers, wallet, raw CSV or error text.
Aggregate corroboration only; no model calls, extraction or network.
"""
import csv
import io
import re
import stat
import zipfile
import zlib
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, localcontext

MODEL = "deepseek-v4-pro"
MAX_ZIP = 8 * 1024 * 1024
MAX_CSV = 8 * 1024 * 1024
COST_HEADER = ("user_id","start_time_iso","end_time_iso","model","name","wallet_type","cost","currency")
AMOUNT_HEADER = ("user_id","start_time_iso","end_time_iso","model","name","api_key_name","api_key","type","price","amount","project_id","project_name")
TYPES = ("request_count","output_tokens","input_cache_hit_tokens","input_cache_miss_tokens")
# Reviewed standard CNY per-token tariffs as of P269; caller freezes the scope.
TARIFFS = {
    "matches_offpeak_schedule": (Decimal("0.0000135"), Decimal("0.00000015"), Decimal("0.0000045")),
    "matches_peak_schedule": (Decimal("0.000027"), Decimal("0.00000030"), Decimal("0.000009")),
}
ZONE = timezone(timedelta(hours=8))

class Hold(ValueError):pass

def need(ok, code):
    if ok is not True:raise Hold(code)

def utc(value):
    need(type(value) is str and re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})",value) is not None,"INVALID_TIME")
    dt=datetime.fromisoformat(value.replace("Z","+00:00"))
    need(dt.utcoffset() is not None,"INVALID_TIME")
    return dt.astimezone(timezone.utc)

def decimal(value):
    need(type(value) is str and 0<len(value)<=64 and re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.[0-9]+)?",value) is not None,"INVALID_DECIMAL")
    return Decimal(value)

def integer(value):
    need(type(value) is str and re.fullmatch(r"(?:0|[1-9][0-9]{0,11})",value) is not None,"INVALID_AMOUNT")
    return int(value)

def csv_rows(raw,header,expected_rows):
    need(type(raw) is bytes and 0<len(raw)<=MAX_CSV,"CSV_SIZE")
    stream=io.StringIO(raw.decode("utf-8-sig", errors="strict"),newline="")
    reader=csv.reader(stream,strict=True)
    need(tuple(next(reader,()))==header,"CSV_SCHEMA")
    result=[]
    for i,row in enumerate(reader,1):
        need(i<=expected_rows,"EXPORT_HAS_OTHER_ROWS")
        need(len(row)==len(header) and all(len(x)<=4096 and "\0" not in x for x in row),"CSV_ROW")
        result.append(dict(zip(header,row)))
    need(len(result)==expected_rows,"MISSING_OR_AMBIGUOUS_MATCH_ROWS")
    return result

def read_zip(raw):
    need(type(raw) is bytes and 0<len(raw)<=MAX_ZIP,"ZIP_SIZE")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos=archive.infolist()
        need(len(infos)==2 and len({x.filename for x in infos})==2,"ZIP_MEMBERS")
        files={}; dates=None
        for member in infos:
            m=re.fullmatch(r"(cost|amount)-(\d{4}-\d{2}-\d{2})_(\d{4}-\d{2}-\d{2})\.csv",member.filename)
            mode=stat.S_IFMT(member.external_attr>>16)
            need(m is not None and not member.is_dir() and mode in (0,stat.S_IFREG)
                 and not member.flag_bits&1 and member.compress_type in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED)
                 and 0<member.file_size<=MAX_CSV and 0<member.compress_size<=MAX_ZIP,"ZIP_MEMBER_INVALID")
            kind, begin, end=m.groups(); pair=(date.fromisoformat(begin),date.fromisoformat(end))
            need(kind not in files and pair[0]<=pair[1] and (dates is None or pair==dates),"ZIP_DATE_OR_MEMBER_MISMATCH")
            dates=pair
            with archive.open(member) as handle:data=handle.read(MAX_CSV+1)
            need(len(data)==member.file_size,"ZIP_LENGTH")
            files[kind]=data
        need(set(files)=={"cost","amount"},"ZIP_MEMBERS")
        return files,dates

def selected_rows(rows,start,end):
    result=[]
    for row in rows:
        need(row["model"]==row["name"]==MODEL,"MODEL_BINDING_MISMATCH")
        a,b=utc(row["start_time_iso"]),utc(row["end_time_iso"])
        need(a<b and a<=start<=end<b,"OVERLAPPING_OR_INCOMPLETE_BUCKET")
        local=a.astimezone(ZONE)
        need(local.minute==local.second==local.microsecond==0 and b-a==timedelta(hours=1),"NOT_EXACT_HOURLY_BUCKET")
        result.append((a,b,row))
    return result

def reconcile(raw_zip,*,model,observed_start,observed_end,request_count,
              output_tokens,input_cache_hit_tokens,input_cache_miss_tokens,
              attempts,unknown_or_pending,tariff_profile):
    base={"schema":"DF-DEEPSEEK-PRO-HOUR-RECONCILIATION/1","scope":"OFFICIAL_FORMAT_OWNER_SELECTED_EXPORT_AGGREGATE_ONLY",
          "per_request_ids_independently_matched":False,"independent_account_exclusivity_proof":False,
          "invoice_or_cash_settlement_proven":False,"native_dot_cost":"UNKNOWN","whole_successful_task_cost":"UNKNOWN","formal_G2":False}
    try:
        expected=dict(zip(TYPES,(request_count,output_tokens,input_cache_hit_tokens,input_cache_miss_tokens)))
        need(type(model)is str and model==MODEL and all(type(v)is int and 0<=v<=999999999999 for v in expected.values()) and request_count>0,"INVALID_EXPECTATION")
        need(type(attempts)is int and attempts==request_count and type(unknown_or_pending)is int and unknown_or_pending==0,"INCOMPLETE_RUNTIME_LEDGER")
        need(type(tariff_profile)is str and tariff_profile in TARIFFS,"INVALID_EXPECTED_TARIFF")
        start,end=utc(observed_start),utc(observed_end);need(start<=end,"INVALID_OBSERVATION_INTERVAL")
        files,dates=read_zip(raw_zip);need(dates[0]<=start.astimezone(ZONE).date()<=end.astimezone(ZONE).date()<=dates[1],"OBSERVATION_OUTSIDE_EXPORT_DATE")
        costs=selected_rows(csv_rows(files["cost"],COST_HEADER,1),start,end)
        amounts=selected_rows(csv_rows(files["amount"],AMOUNT_HEADER,4),start,end)
        bucket=costs[0][:2];need(all(item[:2]==bucket for item in amounts),"MIXED_BUCKET")
        cost=costs[0][2];rows=[x[2] for x in amounts]
        need(len({r["user_id"] for r in rows+[cost]})==1 and bool(cost["user_id"].strip()),"MIXED_OR_MISSING_USER")
        need(len({(r["api_key"],r["api_key_name"]) for r in rows})==1 and bool(rows[0]["api_key"].strip()),"MIXED_OR_MISSING_KEY")
        need(len({(r["project_id"],r["project_name"]) for r in rows})==1 and bool(rows[0]["project_id"].strip()),"MIXED_OR_MISSING_PROJECT")
        need(cost["currency"]=="CNY" and cost["wallet_type"]=="Paid","UNREVIEWED_COST_CURRENCY_OR_WALLET")
        by_type={r["type"]:r for r in rows}
        need(set(by_type)==set(TYPES) and len(by_type)==len(rows),"MISSING_OR_DUPLICATE_TYPE")
        got={k:integer(by_type[k]["amount"]) for k in TYPES}
        need(got==expected,"COUNT_MISMATCH");need(by_type["request_count"]["price"]=="","REQUEST_PRICE_NOT_BLANK")
        prices=tuple(decimal(by_type[k]["price"]) for k in TYPES[1:])
        need(prices==TARIFFS[tariff_profile],"FROZEN_TARIFF_MISMATCH")
        with localcontext() as ctx:
            ctx.prec=100
            subtotals={k:Decimal(got[k])*p for k,p in zip(TYPES[1:],prices)}
            total=sum(subtotals.values(),Decimal(0));reported=decimal(cost["cost"])
            need(total==reported,"PROVIDER_COST_MISMATCH")
            def fmt(v):return format(v.normalize(),"f")
            return dict(base,status="AGGREGATE_EXACT_MATCH",reason=None,model=MODEL,
                bucket_start_iso=bucket[0].astimezone(ZONE).isoformat(),bucket_end_iso=bucket[1].astimezone(ZONE).isoformat(),
                request_count=got["request_count"],output_tokens=got["output_tokens"],input_cache_hit_tokens=got["input_cache_hit_tokens"],
                input_cache_miss_tokens=got["input_cache_miss_tokens"],input_tokens=got["input_cache_hit_tokens"]+got["input_cache_miss_tokens"],
                total_tokens=sum(got[k] for k in TYPES[1:]),currency="CNY",tariff_match=tariff_profile,
                price_per_token_cny={k:fmt(p) for k,p in zip(TYPES[1:],prices)},
                subtotals_cny={k:fmt(v) for k,v in subtotals.items()},provider_reported_service_cost_cny=fmt(reported),
                calculated_service_cost_cny=fmt(total),provider_cost_exact=True,observed_counts_exact=True)
    except Hold as exc:
        return dict(base,status="HOLD_UNKNOWN",reason=str(exc))
    except (ValueError,TypeError,KeyError,AttributeError,UnicodeError,OverflowError,RuntimeError,NotImplementedError,zipfile.BadZipFile,zlib.error,csv.Error,EOFError,OSError):
        return dict(base,status="HOLD_UNKNOWN",reason="INVALID_OR_UNREADABLE_EXPORT")
