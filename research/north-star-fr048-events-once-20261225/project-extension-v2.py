import ast,base64,gzip,hashlib,html,json,os,statistics,subprocess
from pathlib import Path
from html.parser import HTMLParser
ROOT=Path(__file__).resolve().parent
BLOBS={"part1":"676b242b639a2dad739f118a51986ec3d1605a00","part2":"cdf51c3fc05cce8d81e5cd09b4527d4ce3b579c2","fr037":"c1b3749a13476213b684e76aca6f81b5c037fc74","fr040":"ee9f76d1d9bfac533553093d7af2c546a0c62e6c","fr041":"12c4e3e1752e407253c2b64199490f57ef10cbad","fr042":"74da61bef1201d642d95e45dac75c89b2b88d8ed","fr043":"da9c4fec20c894fcab31b58686c50be70b5608cb","fr044":"e7697d915bbaa3f2701ac75003f0bd783695add8","fr045":"9547ef0aab8429e785f0fc1ed2dde098b5eaf24f","fr046":"6ad09a187a1bd403dc9ced2ad8088229e70d9046","fr047":"c52df26fa9d1a32d30ae23f2140e380b87d78339"}
def need(v,m):
    if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def enc(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False,ensure_ascii=False).encode()
def strict(b):
    def pairs(xs):
        r={}
        for k,v in xs:need(k not in r,'DUPLICATE_KEY');r[k]=v
        return r
    return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('NONFINITE')))
def blob(name):
    p=ROOT/'sources'/name;need(p.is_file() and not p.is_symlink(),'SOURCE_FILE')
    b=p.read_bytes();need(hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==BLOBS[name],'GIT_BLOB_PIN');return b
ARCHIVE_PINS={'actual.json':'6ebd892ca90646a8b3c09d3936039e19374dd654c49a3794700b979114b23b57','project.py':'ffffa3150210a7e22fb8711b075e05bdbf2e52604fb6fdd6708a5bac4157140b','projection.json':'2da773b2277d2db14f9728dbefe3bf28ffcf58802e685979421b8fe8bccd74cb','render.py':'45a2b493d725f03def47c5632b66fdd757142e0d3c3082829e7432bf1013e3a4','test_projection.py':'868ee0892401bee9641c7f59dcd12582a0291a1c239e1403353dcf8f7dffacd3','tests.json':'eddb93c123d0a6e7d45ac34eec42eb74310d70f2f307ca9a39bab69ff4304f81','v5/dist/.openai/hosting.json':'b99eb9ac77967c36eb0bf77e8a719c3181c22fb5abd35dc6e8089baeaeed6c98','v5/dist/app.js':'848e70eec665653a666d3c409dbee86aae2314f9e860d1ab67635cb4aad7e5f5','v5/dist/index.html':'ccb38bb50c9a8ea85aac9b10388db85c77ce827cea1b212f4177dc937616c238','v5/dist/style.css':'8430ef8e7fd227992bdb68cf50f8bf7d9dc86bf58b40dfdd847ce0cbf91b5dbd'}
def base_assets():
    b1,b2=blob('part1'),blob('part2');need((len(b1),len(b2))==(55000,53316),'PART_LENGTH')
    outer=b1+b2;need(sha(outer)=='0fd61668ec1b4e6e8e81fd9916438d116f12b941678f680a51663f94b8210b53','OUTER')
    j=strict(outer);raw=gzip.decompress(base64.b64decode(j['data'],validate=True))
    need(sha(raw)==j['raw_sha256']=='ce218721a2c44fb15982563281d7feaa3ae8ec5fa47ca8c4671453eb6edf7c5f','INNER')
    a=strict(raw);need(a['sha256']==ARCHIVE_PINS and set(a['files'])==set(ARCHIVE_PINS),'FILE_SET')
    files={k:base64.b64decode(v,validate=True) for k,v in a['files'].items()}
    need(all(sha(files[k])==h for k,h in ARCHIVE_PINS.items()),'FILE_SHA')
    return files
def build():
    old=base_assets();base=strict(old['projection.json'])
    names=['fr037']+['fr'+str(i).zfill(3) for i in range(40,48)]
    raw={k:blob(k) for k in names};r={k:strict(v) for k,v in raw.items()}
    need(all(r[k]['round']=='DF-FR-'+k[2:] for k in names),'ROUND')
    a,b,c,native_receipt,d,e,f,g,i=(r[k] for k in names)
    need(a['projection_sha']==sha(old['projection.json']) and a['implementation']['project_sha']==sha(old['project.py']) and a['implementation']['render_sha']==sha(old['render.py']),'FR037_BIND')
    need(len(base['historical']['cases'])==a['actual']['historical_cases'] and len(base['evolved']['cases'])==a['actual']['evolved_cases'] and len(base['attempts'])==a['actual']['lineage_attempts'],'FR037_TOTAL')
    cap=b['actual']; need(cap['real_data'] is False and cap['valid']==cap['cases']*100000 and cap['warmup']==cap['cases']*5,'FR040_COUNTS')
    need(d['case_binding']['original_result_sha256']==b['result_sha'],'FR043_FR040_BIND')
    pr=d['profile'];runs=pr['corrected_runs'];need(len(runs)==3 and all(x['result_sha']==pr['result_checkpoint_sha256'] and x['valid_events']==pr['valid_events_per_run'] for x in runs),'PROFILE_BIND')
    re=e['actual'];need(re['baseline_sha']==re['recovered_sha'] and re['valid_events']==re['cases']*(re['bars_per_case']-5) and re['warmup_events']==re['cases']*5 and re['start_committed']+re['new_process_computed_only_missing']==re['cases'] and re['repeat_resume_computed']==0,'FR044_BIND')
    need(f['actual']['result_sha']==pr['result_checkpoint_sha256'] and f['manifest_sha256']==pr['manifest_sha256'],'FR045_BIND')
    bench=g['actual']['benchmark'];pairs=bench['pairs'];need(bench['comparison_baseline_sha']==pr['result_checkpoint_sha256'] and bench['full_payload_nonprovenance_exact'] is True and len(bench['records'])==6 and len(pairs)==3,'FR046_BIND')
    ratios=[v['candidate_ns']/v['original_ns'] for v in pairs];kernel=[v['step_counter_candidate_ns']/v['step_counter_original_ns'] for v in pairs]
    need(statistics.median(ratios)==bench['median_candidate_over_original'] and statistics.median(kernel)==bench['median_step_counter_ratio'],'FR046_RATIO')
    raw47=i['actual_assets']
    need(all(sha(v['utf8'].encode())==v['sha256'] for v in raw47.values()),'FR047_ASSET')
    counter=strict(raw47['receipt.json']['utf8']);need(counter['source_pins']['baseline.json']==re['baseline_sha'] and counter['actual_market_data'] is False and counter['kernel_rerun'] is False,'FR047_BIND')
    wrong=counter['records'];need(len(wrong)==2 and all(x['verifier_accepted'] and not x['trusted_equality'] and x['trusted_summary_sha']==re['baseline_sha'] and x['trusted_ledger_sha']==re['ledger_sha'] for x in wrong),'FR047_COUNTER')
    for v in wrong:
        out=raw47[v['mode']+'-result.json'];need(out['sha256']==v['recovered_summary_sha'],'FR047_RESULT_BIND')
    need(d['case_binding']['cli_test']['candidate_mutant_rebound_outer_hash']['exit']==2 and d['case_binding']['cli_test']['original_mutant_rebound_outer_hash']['exit']==0,'CLI_CONTROL')
    gate=c['actual'];native=native_receipt['actual'];need(gate['real_requests']==native['real_requests']==0 and native['real_data'] is False and native['status']=='HOLD','REAL_GATE')
    projection={'schema':'DF-FR-M11-PUBLIC-RECEIPT-EXTENSION/1','scope':'LOCAL_STATIC_SYNTHETIC_CANDIDATE_NOT_DEPLOYED','base':{'round':a['round'],'projection_sha256':a['projection_sha'],'historical_cases':a['actual']['historical_cases'],'evolved_cases':a['actual']['evolved_cases'],'lineage_attempts':a['actual']['lineage_attempts'],'legacy_render_assets':{k:ARCHIVE_PINS[k] for k in ('v5/dist/index.html','v5/dist/app.js','v5/dist/style.css')},'deployment_archive_not_reconstructed':True},'source_receipts':{k:{'git_blob_sha1':BLOBS[k],'sha256':sha(raw[k]),'status':r[k]['status']} for k in names},
         'capacity':{'round':b['round'],'status':b['status'],'actual':cap,'seconds':cap['elapsed_ns']/1e9,'peak_gib':cap['peak_rss_kib']/1048576,'result_sha':b['result_sha'],'limits':b['limits']},
         'qualification':{'cloud_synthetic':{'round':c['round'],'status':c['status'],'rows':gate['rows'],'real_requests':gate['real_requests'],'real_mode':gate['real_mode']},'native':{'round':r['fr042']['round'],'status':r['fr042']['status'],'stage':native['stage'],'reason':native['token']['reason'],'real_requests':native['real_requests'],'real_data':native['real_data']}},
         'structural_verification':{'round':d['round'],'status':d['status'],'cli':d['case_binding']['cli_test'],'notes':d['case_binding']['notes'],'profile':{'cases':pr['verified_case_count'],'valid_events_per_run':pr['valid_events_per_run'],'runs':len(runs),'median_overall_seconds':statistics.median(x['overall_ns'] for x in runs)/1e9}},
         'recovery':{'round':e['round'],'status':e['status'],'actual':re,'limits':e['limits']},
         'hotspot':{'round':f['round'],'status':f['status'],'valid_events':f['actual']['valid_events'],'overall_ns':f['actual']['overall_ns'],'step_call_ns':f['actual']['narrow_ns']['step_call_including_slices'],'profiling':f['actual']['profiling']},
         'optimization':{'round':g['round'],'status':g['status'],'parity':g['actual']['parity'],'median_total_ratio':statistics.median(ratios),'median_step_ratio':statistics.median(kernel),'pairs':pairs,'decision':g['decision'],'independent_finding':g['independent_review']['finding']},
         'binding_counterexamples':{'round':i['round'],'status':i['status'],'records':[{'mode':x['mode'],'verifier_accepted':x['verifier_accepted'],'trusted_equality':x['trusted_equality'],'aggregate_totals_equal':x['aggregate_totals_equal'],'block_sha_changed':x['block_sha_changed'],'baseline_total':x['baseline_total'],'observed_total':x['observed_total']} for x in wrong],'decision':i['decision']},
         'acceptance':{'M7':'HOLD','M8':'HOLD','M11_formal':'HOLD','G2':'HOLD','real_market_import':'HOLD','actual_phone_or_browser':'UNKNOWN','live_refresh_and_remote_control':'NOT_ESTABLISHED','ranking':'NOT_RUN','real_financial_effectiveness':'NOT_ESTABLISHED'},
         'cohort_policy':'Independent observations, never sum across rounds; repeated measurements reuse same workload; no total count across capacity/recovery/profiling/qualification.',
         'actual_market_data':False}
    return old,projection
esc=lambda v:html.escape(str(v),quote=True)
def num(n):return f"{n:,}"
def section(p):
    x=p['capacity'];a=x['actual'];g=p['qualification'];v=p['structural_verification'];r=p['recovery']['actual'];h=p['hotspot'];o=p['optimization'];b=p['binding_counterexamples']
    rows=[]
    def card(title,lines):
        return '<article><strong>'+esc(title)+'</strong>'+''.join('<p>'+esc(line)+'</p>' for line in lines)+'</article>'
    rows.append(card('FR040 · 单次合成规模容量观察',[f"{num(a['cases'])} 个案例 · {num(a['valid'])} 有效分钟事件 · {num(a['warmup'])} 预热事件，独立批次",f"{x['seconds']:.3f} 秒 · 峰值 RSS {x['peak_gib']:.2f} GiB · {num(a['blocks'])} 个区块",'单次合成观测，不是正式 M7/M8、真实行情或投资表现。']))
    rows.append(card('FR041 / FR042 · 真实数据资格仍 HOLD',[f"云端标准账户仅合成准备：{num(g['cloud_synthetic']['rows'])} 行，真实请求 {g['cloud_synthetic']['real_requests']}。",f"原机资格：{g['native']['stage']} / {g['native']['reason']}，真实请求 {g['native']['real_requests']}。",'真实行情导入锁定；未操作金融账户。']))
    cli=v['cli'];pr=v['profile']
    rows.append(card('FR043 · 结果顺序校验与小型诊断',[f"错序完整记录：旧校验器退出 {cli['original_mutant_rebound_outer_hash']['exit']}（误接受），修正版退出 {cli['candidate_mutant_rebound_outer_hash']['exit']}（拒绝）。",f"{num(pr['cases'])} 案例、每次 {num(pr['valid_events_per_run'])} 有效事件，{pr['runs']} 次修正计时中位 {pr['median_overall_seconds']:.3f} 秒。",'仅结构/清单绑定，不等于原始账本重算。']))
    rows.append(card('FR044 · 案例级恢复',[f"{r['cases']} 案例 / {num(r['valid_events'])} 有效分钟事件，首次提交 {r['start_committed']}、重开补算 {r['new_process_computed_only_missing']}、重复恢复补算 {r['repeat_resume_computed']}。",f"基线与恢复 SHA 一致：{str(r['exact_result_equality'])}；保留账本 {num(r['ledger_bytes'])} 字节。",'合成案例完整提交恢复，不是案例内部续跑或跨主机恢复。']))
    rows.append(card('FR045 · 内核热点诊断',[f"{num(h['valid_events'])} 有效事件，带 profiler 整体 {h['overall_ns']/1e9:.3f} 秒，step调用(含切片) {h['step_call_ns']/1e9:.3f} 秒。",'带仪器开销；不与其它主机或FR040规模观测混比。']))
    rows.append(card('FR046 · 性能反证，保留原实现',[f"冻结 {num(o['parity']['valid_events'])} 有效事件，{o['parity']['boundary_cases']} 边界，6次匹配计时。",f"候选/原版总体中位 {o['median_total_ratio']:.4f}（约 {(1-o['median_total_ratio'])*100:.2f}% 快），目标内核阶段中位 {o['median_step_ratio']:.4f}（约 {(o['median_step_ratio']-1)*100:.2f}% 慢）。",'环境噪声不能排除；未证实稳定收益，不采纳候选 A。']))
    rows.append(card('FR047 · 结构验证≠输入输出正确绑定',[f"{len(b['records'])} 个真实执行的合成错绑反例，结构验证均误接受；分别与独立可信基线不一致。",f"交换案例载荷时聚合总量不变：{str(b['records'][0]['aggregate_totals_equal'])}；各自 {b['records'][0]['block_sha_changed']} / {b['records'][1]['block_sha_changed']} 个区块哈希改变。",'可信独立摘要能识别当前反例；仅重新计算自身哈希不证明正确。']))
    rows.append(card('验收与 Owner 关注',[f"M7 {p['acceptance']['M7']} · M8 {p['acceptance']['M8']} · M11正式 {p['acceptance']['M11_formal']} · G2 {p['acceptance']['G2']}",f"真实行情导入 {p['acceptance']['real_market_import']}；实际手机/浏览器 {p['acceptance']['actual_phone_or_browser']}；实时刷新/远程控制 {p['acceptance']['live_refresh_and_remote_control']}。",'不提供收益排名或真实财务统计；本扩展未发布。']))
    refs=''.join('<li>'+esc(k.upper())+' <code>'+esc(v['git_blob_sha1'])+'</code><br><small>SHA-256 '+esc(v['sha256'])+'</small></li>' for k,v in p['source_receipts'].items())
    return '<section class="card evidence fr037-break" id="recent-research"><h2>近期研究进展 · FR040–047</h2><p class="fr037-warning">本地候选 · 固定公开合成证据；历史竞技场与下列独立诊断批次分开展示。同一负载的重复测量不可相加。</p><div class="fr037-grid">'+''.join(rows)+'</div><details><summary>固定原始回执绑定（Git blob SHA / 文件 SHA-256）</summary><ul class="fr037-list">'+refs+'</ul></details></section>'
class Parser(HTMLParser):
    def __init__(self):super().__init__();self.ids=[];self.attrs={k:[] for k in ('arm','arena-id','evolved-id','lineage-id')};self.scripts=[];self.styles=[];self.links=[]
    def handle_starttag(self,tag,attrs):
        d=dict(attrs)
        if 'id' in d:self.ids.append(d['id'])
        for k in self.attrs:
            if 'data-'+k in d:self.attrs[k].append({i[5:]:v for i,v in d.items() if i.startswith('data-')})
        if tag=='script':self.scripts.append(d)
        if tag=='link':self.styles.append(d)
        if tag=='a':self.links.append(d.get('href'))
def main():
    os.umask(0o077)
    old,p=build();source=old['v5/dist/index.html'].decode()
    nav='<p><a href="#recent-research">查看 FR040–047 近期研发与剩余验收缺口</a></p><p class="tag">下方 FR022/FR033/FR035 为历史独立快照。</p>'
    insert=nav+'</header>'+section(p);need(source.count('</header>')==1 and 'recent-research' not in source,'BASE_HTML')
    candidate=source.replace('</header>',insert,1)
    need(candidate.replace(insert,'</header>',1)==source,'LEGACY_BYTE_PRESERVE')
    a=Parser();a.feed(source);b=Parser();b.feed(candidate)
    need(len(b.ids)==len(set(b.ids)) and set(b.ids)-set(a.ids)=={'recent-research'} and b.attrs==a.attrs and [len(v) for v in b.attrs.values()]==[3,p['base']['historical_cases'],p['base']['evolved_cases'],p['base']['lineage_attempts']],'DOM_COUNTS')
    need(a.scripts==b.scripts and a.styles==b.styles and b.links==a.links[:3]+['#recent-research']+a.links[3:],'NO_EXTERNAL_ADDITION')
    out=ROOT/'candidate';out.mkdir(mode=0o700);dist=out/'dist';dist.mkdir(mode=0o700)
    files={'index.html':candidate.encode(),'app.js':old['v5/dist/app.js'],'style.css':old['v5/dist/style.css']}
    for k,v in files.items():
        with (dist/k).open('xb') as f:f.write(v)
    with (out/'projection.json').open('xb') as f:f.write(enc(p))
    # Reuse the exact existing fixed test's mock DOM interaction program, not its old source-building loop.
    tree=ast.parse(old['test_projection.py']);scripts=[ast.literal_eval(n.value) for n in ast.walk(tree) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='script' for t in n.targets)]
    need(len(scripts)==1 and isinstance(scripts[0],str),'MOCK_TEST_PIN')
    subprocess.run(['node','--check',str(dist/'app.js')],check=True,timeout=15)
    result=subprocess.run(['node','-e',scripts[0],json.dumps(b.attrs),str(dist/'app.js')],check=True,capture_output=True,text=True,timeout=15)
    mock=strict(result.stdout);need(mock=={'status':'PASS_MOCK_DOM','legacy':124,'evolved':32,'lineage':63},'MOCK_DOM')
    need('minmax(min(100%,280px),1fr)' in files['style.css'].decode() and '@media(max-width:480px)' in files['style.css'].decode(),'RESPONSIVE_STRUCTURE')
    receipt={'status':'PASS_SCOPED_LOCAL_STATIC_PROJECTION_AND_REUSED_MOCK_DOM','projection_sha256':sha((out/'projection.json').read_bytes()),'source_program_sha256':sha(Path(__file__).read_bytes()),'render_files_sha256':{k:sha(v) for k,v in files.items()},'verified_source_receipts':p['source_receipts'],'base_archive_outer_sha256':'0fd61668ec1b4e6e8e81fd9916438d116f12b941678f680a51663f94b8210b53','base_inner_sha256':'ce218721a2c44fb15982563281d7feaa3ae8ec5fa47ca8c4671453eb6edf7c5f','base_projection_sha256':p['base']['projection_sha256'],'legacy_snapshot_reversible_insertion':True,'legacy_rows':{k:len(v) for k,v in b.attrs.items()},'mock_dom':mock,'dom_unique_ids':len(b.ids),'no_new_external_links_or_scripts':True,'actual_browser_or_phone':'UNKNOWN','deployment':'NOT_DONE','M11_formal':'HOLD','real_data':False}
    with (out/'receipt.json').open('xb') as f:f.write(enc(receipt))
    print(json.dumps(receipt,sort_keys=True,ensure_ascii=False))
if __name__=='__main__':main()
