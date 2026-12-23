import csv,io,json,stat,unittest,warnings,zipfile
from unittest.mock import patch
import deepseek_export_reconcile as R
COST_NAME='cost-2026-12-23_2026-12-23.csv'
AMOUNT_NAME='amount-2026-12-23_2026-12-23.csv'
USER='PRIVATE_TEST_USER'
KEY='PRIVATE_TEST_KEY_VALUE'
KEY_NAME='PRIVATE_TEST_KEY_NAME'
PROJECT='PRIVATE_TEST_PROJECT_ID'
PROJECT_NAME='PRIVATE_TEST_PROJECT_NAME'
BEGIN='2026-12-23T13:00:00+08:00'
END='2026-12-23T14:00:00+08:00'
PRICES={'output_tokens':'0.0000135','input_cache_hit_tokens':'0.00000015','input_cache_miss_tokens':'0.0000045'}
EXPECT=dict(model=R.MODEL,observed_start='2026-12-23T05:35:23Z',observed_end='2026-12-23T05:35:32Z',request_count=3,output_tokens=407,input_cache_hit_tokens=2944,input_cache_miss_tokens=1383,attempts=3,unknown_or_pending=0,tariff_profile='matches_offpeak_schedule')
def rows():
    common={'user_id':USER,'start_time_iso':BEGIN,'end_time_iso':END,'model':R.MODEL,'name':R.MODEL}
    cost=[dict(common,wallet_type='Paid',cost='0.0121596000000000',currency='CNY')]
    amounts=[dict(common,api_key_name=KEY_NAME,api_key=KEY,type=k,price=PRICES.get(k,''),amount=str(n),project_id=PROJECT,project_name=PROJECT_NAME) for k,n in zip(R.TYPES,(3,407,2944,1383))]
    return cost,amounts
def csv_bytes(header,data):
    buf=io.StringIO(newline='');w=csv.DictWriter(buf,fieldnames=header);w.writeheader();w.writerows(data)
    return buf.getvalue().encode('utf-8-sig')
def archive(cost,amount,*,cost_header=R.COST_HEADER,amount_header=R.AMOUNT_HEADER,extra=None,cost_name=COST_NAME,symlink=False):
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w',compression=zipfile.ZIP_DEFLATED) as z:
        if symlink:
            x=zipfile.ZipInfo(cost_name);x.create_system=3;x.external_attr=(stat.S_IFLNK|0o777)<<16;z.writestr(x,csv_bytes(cost_header,cost))
        else:z.writestr(cost_name,csv_bytes(cost_header,cost))
        z.writestr(AMOUNT_NAME,csv_bytes(amount_header,amount))
        if extra is not None:
            with warnings.catch_warnings():
                warnings.simplefilter('ignore',UserWarning);z.writestr(extra,b'ignored')
    return b.getvalue()
class ReconcileTests(unittest.TestCase):
    def run_case(self,cost=None,amount=None,**kw):
        c,a=rows();c=c if cost is None else cost;a=a if amount is None else amount
        return R.reconcile(archive(c,a),**dict(EXPECT,**kw))
    def private_free(self,r):
        wire=json.dumps(r)
        for x in (USER,KEY,KEY_NAME,PROJECT,PROJECT_NAME,'Paid'):self.assertNotIn(x,wire)
        self.assertFalse(r['per_request_ids_independently_matched'] or r['independent_account_exclusivity_proof'] or r['invoice_or_cash_settlement_proven'] or r['formal_G2'])
    def hold(self,r):
        self.assertEqual(r['status'],'HOLD_UNKNOWN',r);self.private_free(r)
        self.assertNotIn('provider_reported_service_cost_cny',r)
        self.assertNotIn('calculated_service_cost_cny',r)
        self.assertNotIn('request_count',r)
    def test_exact_p267_shape_synthetic(self):
        r=self.run_case();self.assertEqual(r['status'],'AGGREGATE_EXACT_MATCH',r)
        self.assertEqual(r['provider_reported_service_cost_cny'],'0.0121596')
        self.assertEqual(r['calculated_service_cost_cny'],'0.0121596')
        self.assertEqual((r['request_count'],r['input_tokens'],r['output_tokens'],r['total_tokens']),(3,4327,407,4734))
        self.assertEqual(r['bucket_start_iso'],BEGIN);self.assertEqual(r['bucket_end_iso'],END)
        self.assertEqual(r['tariff_match'],'matches_offpeak_schedule');self.private_free(r)
    def test_count_and_unknown_ledger_mismatch(self):
        for k in ('request_count','output_tokens','input_cache_hit_tokens','input_cache_miss_tokens'):
            with self.subTest(k=k):self.hold(self.run_case(**{k:EXPECT[k]+1}))
        self.hold(self.run_case(unknown_or_pending=1));self.hold(self.run_case(attempts=4));self.hold(self.run_case(request_count=True))
    def test_mixed_key_project_user_and_name(self):
        for field in ('user_id','api_key','api_key_name','project_id','project_name','name'):
            c,a=rows();a[0][field]='other';self.hold(self.run_case(c,a))
        c,a=rows();c[0]['user_id']='other';self.hold(self.run_case(c,a))
    def test_invalid_currency_and_wallet_split(self):
        c,a=rows();c[0]['currency']='USD';self.hold(self.run_case(c,a))
        c,a=rows();c[0]['wallet_type']='other';self.hold(self.run_case(c,a))
        c,a=rows();c.append(dict(c[0],wallet_type='other'));self.hold(self.run_case(c,a))
    def test_duplicate_missing_extra_rows_and_types(self):
        c,a=rows();a[3]['type']=a[2]['type'];self.hold(self.run_case(c,a))
        c,a=rows();self.hold(self.run_case(c,a[:-1]));self.hold(self.run_case([],a))
        self.hold(self.run_case(c,a+[dict(a[0],model='other',name='other')]))
        self.hold(self.run_case(c+[dict(c[0],start_time_iso='2026-12-23T12:00:00+08:00',end_time_iso=BEGIN)],a))
    def test_invalid_and_unfrozen_price(self):
        for value in ('-0.1','NaN','1e-5','0.0000136',''):
            c,a=rows();a[1]['price']=value;self.hold(self.run_case(c,a))
        c,a=rows();a[0]['price']='0';self.hold(self.run_case(c,a))
        self.hold(self.run_case(tariff_profile='matches_peak_schedule'))
        # Compensating altered price and cost must not pass.
        c,a=rows();a[1]['price']='0.000027';c[0]['cost']='0.0176541';self.hold(self.run_case(c,a))
    def test_invalid_amount_and_cost_mismatch(self):
        for bad in ('-1','3.0','+3','3e0',''):
            c,a=rows();a[0]['amount']=bad;self.hold(self.run_case(c,a))
        for bad in ('0.0121597','NaN','-0.0121596','1e-2',''):
            c,a=rows();c[0]['cost']=bad;self.hold(self.run_case(c,a))
    def test_half_open_time_and_timezone_fail_closed(self):
        for end in ('2026-12-23T14:00:00+08:00','2026-12-23T13:35:32','2026-12-24T13:35:32+08:00'):
            self.hold(self.run_case(observed_end=end))
        c,a=rows();a[0]['end_time_iso']='2026-12-23T13:35:25+08:00';self.hold(self.run_case(c,a))
        c,a=rows();a[0]['start_time_iso']='2026-12-23T13:00:01+08:00';self.hold(self.run_case(c,a))
        self.hold(self.run_case(observed_start='2026-12-23T13:36:00+08:00'))
    def test_zip_paths_symlinks_duplicates_and_size(self):
        c,a=rows()
        for raw in (b'bad ZIP',archive(c,a,cost_name='../'+COST_NAME),archive(c,a,symlink=True),archive(c,a,extra=COST_NAME),archive(c,a,extra='other.txt'),archive(c,a,cost_name='cost-2026-12-22_2026-12-22.csv')):
            self.hold(R.reconcile(raw,**EXPECT))
        with patch.object(R,'MAX_ZIP',8):self.hold(R.reconcile(archive(c,a),**EXPECT))
    def test_strict_csv_header_and_no_private_error_leakage(self):
        c,a=rows()
        header=tuple(reversed(R.AMOUNT_HEADER));self.hold(R.reconcile(archive(c,a,amount_header=header),**EXPECT))
        c,a=rows();a[0]['price']=KEY;self.hold(self.run_case(c,a))
    def test_same_cost_with_wrong_categories(self):
        c,a=rows()
        # Adding 30 hit tokens and removing one miss token preserves offpeak price sum.
        a[2]['amount']=str(int(a[2]['amount'])+30);a[3]['amount']=str(int(a[3]['amount'])-1)
        self.hold(self.run_case(c,a))
    def test_corrupt_deflate_is_redacted_hold(self):
        import struct, zlib
        c,a=rows();raw=bytearray(archive(c,a))
        with zipfile.ZipFile(io.BytesIO(raw)) as z:offset=z.infolist()[0].header_offset
        n,extra=struct.unpack_from('<HH',raw,offset+26)
        raw[offset+30+n+extra]=7  # reserved DEFLATE block type
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            with self.assertRaises(zlib.error):z.read(z.infolist()[0])
        self.hold(R.reconcile(bytes(raw),**EXPECT))
