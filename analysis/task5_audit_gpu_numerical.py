"""Read-only independent audit of archived GPU numerical results; outputs aggregates only."""
from pathlib import Path
import argparse, csv, hashlib, io, json, math, tarfile
from collections import Counter, defaultdict
import numpy as np

SIZES=(1,2,4,8,16,32,64)
REPEATS={1:3,2:3,4:3,8:3,16:3,32:4,64:8}
ATOL,RTOL=5e-5,1e-4
DATASETS={'im2gps3k':(2997,20,44),'yfcc4k':(4536,220,25)}
RADII=(1,25,100,200,750,1500,2500)
def js(p): return json.loads(Path(p).read_text())
def lines(p): return [json.loads(s) for s in Path(p).read_text().splitlines() if s.strip()]
def tarbytes(t,p): return t.extractfile(p).read()
def tarjs(t,p): return json.loads(tarbytes(t,p))
def tarlines(t,p): return [json.loads(s) for s in tarbytes(t,p).splitlines() if s.strip()]
def npz(p):
 with np.load(p,allow_pickle=False) as z:return {k:z[k] for k in z.files}
def h(x):return hashlib.sha256(x).hexdigest()
def hash_file(path):
 digest=hashlib.sha256()
 with Path(path).open('rb') as stream:
  for block in iter(lambda:stream.read(1024*1024),b''):digest.update(block)
 return digest.hexdigest()
def bind_collected_job(job):
 job=job.resolve()
 root=job.parents[2]
 manifest_path=root/'collection'/'manifest.json'
 manifest=js(manifest_path)
 entries=manifest['files']
 assert isinstance(entries,dict) and entries
 prefix=job.relative_to(root).as_posix()+'/'
 bound=[]
 for member,receipt in entries.items():
  relative=Path(member)
  assert not relative.is_absolute() and '..' not in relative.parts
  target=root/relative
  assert target.is_file() and not target.is_symlink()
  assert target.resolve().is_relative_to(root)
  assert target.stat().st_size==receipt['bytes'] and hash_file(target)==receipt['sha256']
  if member.startswith(prefix):bound.append(member[len(prefix):])
 required={'summary.json','gpu-self-test.json','gpu-search/inputs.json',
           'gpu-search/conditions.jsonl','gpu-search/study-manifest.json',
           'gpu-search/cpu-exact-reconciliation.json',
           'gpu-search/matched-vlm-eligibility.json'}
 assert required.issubset(bound)
 for ds in DATASETS:
  for filename in ['full-reference.npz','full-filter-variants.npz','fresh-records.jsonl',
                   'reference.json','reconciliation.json','batches.jsonl',
                   'sample-reconciliation-mismatches.jsonl']:
   assert 'gpu-search/'+ds+'/'+filename in bound
  for size in SIZES:assert 'gpu-search/'+ds+'/sample-reference-b%d.npz'%size in bound
  for path in (job/'gpu-search'/ds).glob('reference-batch-*.npz'):
   assert path.relative_to(job).as_posix() in bound
 return hash_file(manifest_path)

def distance(a,b):
 la1,lo1,la2,lo2=map(math.radians,(*a,*b));x=math.sin((la2-la1)/2)**2+math.cos(la1)*math.cos(la2)*math.sin((lo2-lo1)/2)**2
 return 2*6371.0088*math.asin(math.sqrt(min(1.,max(0.,x))))
def same(a,b):return bool(np.array_equal(a,b))
def rates(errors):return {str(r):{'correct':int(np.sum(errors<=r)), 'total':len(errors),'accuracy':float(np.mean(errors<=r))} for r in RADII}
def unique_suffix(archive, suffix):
 matches=[m.name for m in archive.getmembers() if m.isfile() and m.name.endswith(suffix)]
 if len(matches)!=1: raise ValueError('Expected one archive member for suffix: '+suffix)
 return matches[0]
def main(job,cpu_archive,embedding_archive,vlm_archive,out):
 report={'schema':'independent-gpu-numerical-audit-v1','datasets':{},'scope':'Archived arrays, routing records and saved VLM predictions; no new inference or GPU execution','limitations':['Full four-million-row metadata is not contained in the collected archive; geographic candidate and photographer semantics are bound to hashed runtime metadata/source and checked through saved filtering variants/receipts, not rebuilt independently from the absent metadata.','Shape-repeat raw arrays are retained for first repeats only; later shape stability is recorded by the executed unchanged helper and its zero discrepancy counts. Every repeat routing record is independently reconciled.','Fixed-policy accuracy replay reuses historical splits/cutoffs and paired VLM answers. It is descriptive, not new calibration or a formal guarantee.']}
 report['input_evidence']={'gpu_collection_manifest_sha256':bind_collected_job(job),
                           'cpu_archive_sha256':hash_file(cpu_archive),
                           'embedding_archive_sha256':hash_file(embedding_archive),
                           'vlm_archive_sha256':hash_file(vlm_archive),
                           'audit_code_sha256':hash_file(__file__)}
 selftest=js(job/'gpu-self-test.json'); assert selftest['status']=='passed';assert len(selftest['checks'])==18 and all(c['passed'] for c in selftest['checks'])
 expected={(case,b,k) for case in ('all_equal','mixed_integer_ties','negative_padding') for b in (1,2,64) for k in (20,220)}
 assert {(c['case'],c['batch_size'],c['depth']) for c in selftest['checks']}==expected
 report['selftest']={'checks':len(selftest['checks']),'all_passed':True,'faiss_tie_order_differences':sum(not c['cpu_faiss_same_tie_order'] for c in selftest['checks']),'faiss_score_differences':sum(not c['cpu_faiss_same_scores'] for c in selftest['checks'])}
 sanity=js(job/'gpu-search/sanity.json');assert sanity['queries']==sanity['top1_row_agreement']==64;report['sanity']=sanity
 inputs=js(job/'gpu-search/inputs.json');conditions=lines(job/'gpu-search/conditions.jsonl');study=js(job/'gpu-search/study-manifest.json'); recorded_cpu=js(job/'gpu-search/cpu-exact-reconciliation.json');recorded_elig=js(job/'gpu-search/matched-vlm-eligibility.json')
 assert len(conditions)==54 and [c['condition_id'] for c in conditions]==list(range(54))
 assert [{k:c[k] for k in ('condition_id','dataset','batch_size','repeat')} for c in conditions]==study['condition_plan']
 assert {(c['dataset'],c['batch_size'],c['repeat']) for c in conditions}=={(ds,b,r) for ds in DATASETS for b in SIZES for r in range(REPEATS[b])}
 total_batches=0; matched_comparisons=0
 with tarfile.open(cpu_archive) as exact, tarfile.open(embedding_archive) as embed, tarfile.open(vlm_archive) as vlm:
  cpu_root=unique_suffix(exact,'/im2gps3k/full-reference.npz').rsplit('/im2gps3k/',1)[0]
  embedding_root=unique_suffix(embed,'/im2gps3k/selection.json').rsplit('/im2gps3k/',1)[0]
  vlmsel=tarjs(vlm,unique_suffix(vlm,'/selection.json'));assert vlmsel['seed']==20261118 and vlmsel['selection_uses_truth_or_route'] is False
  oldinputs=tarjs(exact,cpu_root+'/inputs.json')
  for ds,(n,depth,nretrieved) in DATASETS.items():
   folder=job/'gpu-search'/ds;cpu_prefix=cpu_root+'/'+ds+'/'
   gpu=npz(folder/'full-reference.npz');cpu=npz(io.BytesIO(tarbytes(exact,cpu_prefix+'full-reference.npz'))); records=lines(folder/'fresh-records.jsonl');cpurecords=tarlines(exact,cpu_prefix+'fresh-records.jsonl'); frozen=tarlines(exact,'comparison/'+ds+'/records.jsonl');names=[r['query_id'] for r in records]
   assert len(names)==len(set(names))==n and names==[r['query_id'] for r in cpurecords]==[r['query_id'] for r in frozen]
   assert names==inputs['datasets'][ds]['query_ids']==oldinputs['datasets'][ds]['query_ids'];assert [r['manifest_row'] for r in records]==list(range(n))
   assert js(folder/'reference.json')['query_ids']==names
   for key in gpu:
    assert gpu[key].shape==cpu[key].shape==(n,depth if key.startswith('deep') else 20)
    assert np.isfinite(gpu[key]).all()
    if key.endswith('rows'):assert gpu[key].dtype==np.int64 and np.all((gpu[key]>=0)&(gpu[key]<4122119));assert all(len(set(row))==len(row) for row in gpu[key])
    else: assert gpu[key].dtype==np.float32 and np.all(np.diff(gpu[key],axis=1)<=1e-5)
   chunks=sorted(folder.glob('reference-batch-*.npz'));seen=[]
   for p in chunks:
    z=npz(p);positions=z['manifest_rows'];seen.extend(positions.tolist())
    for key in gpu:assert same(z[key],gpu[key][positions])
   assert seen==list(range(n))
   selection=tarjs(embed,embedding_root+'/'+ds+'/selection.json'); timing=selection['timing_rows'];assert len(set(timing))==len(timing)==512 and timing==inputs['datasets'][ds]['timing_rows'];assert selection['query_ids']==names
   eb=tarbytes(embed,embedding_root+'/'+ds+'/E_g3_'+ds+'.npy');e=np.load(io.BytesIO(eb),allow_pickle=False); assert e.shape==(n,2304) and e.dtype==np.float32 and np.isfinite(e).all();assert h(eb)==inputs['datasets'][ds]['array_sha256']; del e,eb
   frozen_rows=np.load(io.BytesIO(tarbytes(exact,'comparison/'+ds+'/rows.npy')),allow_pickle=False);frozen_scores=np.load(io.BytesIO(tarbytes(exact,'comparison/'+ds+'/scores.npy')),allow_pickle=False)
   vs=vlmsel['datasets'][ds];assert vs['sample_count']==256 and vs['sample_escalated_count']==256-nretrieved
   assert [v['manifest_row'] for v in vs['images']]==timing[:256]
   assert vs['source']['records_sha256']==h(tarbytes(exact,'comparison/'+ds+'/records.jsonl')) and vs['source']['manifest_sha256']==h(tarbytes(exact,'comparison/'+ds+'/query_csv.csv'))
   for row,v in zip(timing[:256],vs['images']):
    image=selection['images'][row];assert v['filename']==image['filename'] and v['sha256']==image['sha256'] and v['frozen_route']==frozen[row]['route']
   assert sum(frozen[r]['route']=='retrieval' for r in timing[:256])==nretrieved
   cc=Counter();fc=Counter();mismatchrows=[]; frozenmismatch=[]
   geocache_fresh_difference=0;accepted_retrieval_coordinate_changes=0
   for i,(g,c,f) in enumerate(zip(records,cpurecords,frozen)):
    assert g['threshold']==f['threshold']
    assert g['route']==('retrieval' if g['score'] is not None and g['score']>=g['threshold'] else 'vlm')
    assert g['score']==g['signals']['agreement']
    reasons=[]
    for arr,label in [('deep_rows','deep'),('rows','top20')]:
     if not same(gpu[arr][i],cpu[arr][i]):reasons.append(label+'_order')
     if set(gpu[arr][i])!=set(cpu[arr][i]):reasons.append(label+'_set')
    for key,label in [('score','agreement_score'),('route','route'),('retrieval','retrieval_coordinates')]:
     if g[key]!=c[key]:reasons.append(label)
    cc.update(reasons)
    if reasons:mismatchrows.append(i)
    reasons=[]
    if not same(gpu['rows'][i],frozen_rows[i]):reasons.append('ordered_neighbor_ids')
    if not np.allclose(gpu['scores'][i],frozen_scores[i],atol=ATOL,rtol=RTOL):reasons.append('neighbor_scores')
    for key in ('score','threshold','route'):
     if g[key]!=f[key]:reasons.append(key)
    if g['retrieval']!=f['predictions']['retrieval']:reasons.append('retrieval_coordinates')
    if (g['signals'] is None)!=(f['features'] is None):reasons.append('signals_missing')
    elif f['features'] is not None:
     for k,v in g['signals'].items():
      e=f['features'][k]
      if (v is None)!=(e is None) or v is not None and not math.isclose(v,e,abs_tol=ATOL,rel_tol=RTOL):reasons.append('signal_'+k)
    fc.update(reasons)
    if reasons:frozenmismatch.append(i)
    if g['route']=='retrieval' and c['route']=='retrieval' and g['retrieval']!=c['retrieval']:accepted_retrieval_coordinate_changes+=1
    if (g['retrieval'] if g['route']=='retrieval' else f['predictions']['vlm'])!=(c['retrieval'] if c['route']=='retrieval' else f['predictions']['vlm']):geocache_fresh_difference+=1
   rec=recorded_cpu[ds]
   assert dict(cc)=={k:v for k,v in rec['mismatch_counts'].items() if v}
   assert mismatchrows==[r['manifest_row'] for r in rec['mismatches']]
   assert float(np.max(np.abs(gpu['deep_scores']-cpu['deep_scores'])))==rec['deep_score_max_abs_difference']
   fr=js(folder/'reconciliation.json');assert frozenmismatch==[r['manifest_row'] for r in fr['mismatches']]
   assert dict(fc)==dict(Counter(reason for r in fr['mismatches'] for reason in r['reasons']))
   variants=npz(folder/'full-filter-variants.npz');assert same(variants['photographer_rows'],gpu['rows']) and same(variants['photographer_scores'],gpu['scores'])
   assert same(variants['unfiltered_rows'],gpu['deep_rows'][:,:20]) and same(variants['unfiltered_scores'],gpu['deep_scores'][:,:20])
   for i,r in enumerate(records):
    assert r['filtering']=={'returned':20,'excluded':0,'surviving':20,'complete':True}
    assert 0<=r['deep_own_exclusions']<=r['deep_photographer_exclusions']<=depth-20
    for variant in ('own','photographer'):
     selected=variants[variant+'_rows'][i];positions=[int(np.flatnonzero(gpu['deep_rows'][i]==row)[0]) for row in selected];assert positions==sorted(positions);assert same(variants[variant+'_scores'][i],gpu['deep_scores'][i,positions])
   batches=lines(folder/'batches.jsonl');total_batches+=len(batches);mismatches=lines(folder/'sample-reconciliation-mismatches.jsonl');mismatch_by=defaultdict(list)
   for x in mismatches:
    assert x['condition_id'] in {c['condition_id'] for c in conditions if c['dataset']==ds}
    mismatch_by[x['condition_id']].append(x)
   shape_changes={};eligibility={};all_sample_route_changes=0
   for size in SIZES:
    z=npz(folder/('sample-reference-b%d.npz'%size));assert z['manifest_rows'].tolist()==timing
    shape_changes[str(size)]={'deep_order_vs_full_reference':int(np.any(z['deep_rows']!=gpu['deep_rows'][timing],axis=1).sum()),'top20_order_vs_full_reference':int(np.any(z['rows']!=gpu['rows'][timing],axis=1).sum())}
    elig=[]
    for c in (x for x in conditions if x['dataset']==ds and x['batch_size']==size):
     cid=c['condition_id'];bs=[b for b in batches if b['condition_id']==cid];assert len(bs)==512//size
     assert sum(b['count'] for b in bs)==c['queries']==512 and c['batches']==len(bs)
     assert c['repeated_shape_mismatch_batches']==0
     for offset,b in zip(range(0,512,size),bs):
      assert b['dataset']==ds and b['batch_size']==size and b['repeat']==c['repeat'] and b['sample_offset']==offset and b['manifest_rows']==timing[offset:offset+size] and b['count']==size and b['full_batch'] and b['depth']==depth
     updates={};mcount=0;keys=set()
     for item in mismatch_by[cid]:
      offset=item['sample_offset'];assert offset not in keys;keys.add(offset);assert offset%size==0 and 0<=offset<512
      assert item['dataset']==ds and item['batch_size']==size and item['repeat']==c['repeat'] and item['queries']==size and item['status']=='mismatch'
      assert item['mismatch_queries']==len(item['mismatches'])>0
      mcount+=len(item['mismatches'])
      for diff in item['mismatches']:
       row=diff['manifest_row'];assert row in timing[offset:offset+size] and row not in updates and diff['query_id']==names[row]
       assert diff['frozen_route']==frozen[row]['route'] and (('route' in diff['reasons'])==(diff['fresh_route']!=diff['frozen_route']))
       updates[row]=diff['fresh_route']
     assert mcount==c['frozen_mismatch_queries']
     changed=[row for row in timing if updates.get(row,frozen[row]['route'])!=frozen[row]['route']]
     all_sample_route_changes+=len(changed)
     matched_changed=set(changed)&set(timing[:256]);assert not matched_changed
     actual_escalated={names[row] for row in timing[:256] if updates.get(row,frozen[row]['route'])=='vlm'}
     assert actual_escalated=={v['filename'] for v in vs['images'] if v['frozen_route']=='vlm'}
     matched_comparisons+=256;elig.append(True)
    assert len(elig)==REPEATS[size]
    eligibility[str(size)]={'repeats':len(elig),'all_matched_membership':all(elig),'retrieval':nretrieved,'escalated':256-nretrieved}
    reported=recorded_elig['datasets'][ds][str(size)]
    assert reported['eligible'] is all(elig) and reported['historical_retrieval_queries']==nretrieved and reported['historical_escalated_queries']==256-nretrieved
    expected_conditions=[c for c in conditions if c['dataset']==ds and c['batch_size']==size]
    assert len(reported['repeats'])==len(expected_conditions)
    for observed,expected_condition in zip(reported['repeats'],expected_conditions):
     assert observed['condition_id']==expected_condition['condition_id'] and observed['repeat']==expected_condition['repeat'] and observed['eligible'] is True and observed['matched_queries']==256 and observed['route_changes']==0 and observed['changes']==[]
   truthrows=list(csv.DictReader(io.StringIO(tarbytes(exact,'comparison/'+ds+'/query_csv.csv').decode())));assert [r['IMG_ID'] for r in truthrows]==names
   truth=np.asarray([[float(r['LAT']),float(r['LON'])] for r in truthrows]);assert truth.shape==(n,2) and np.isfinite(truth).all()
   errors={'gpu_geocache':[],'gpu_retrieval':[],'paired_vlm':[],'frozen_geocache':[],'cpu_fresh_geocache':[]};final_changed=0;frozen_retrieval_accepted_changed=0;unchanged_vlm=0
   for g,c,f,y in zip(records,cpurecords,frozen,truth):
    vlm_gps=f['predictions']['vlm']; oldgps=f['predictions']['geocache'];newgps=g['retrieval'] if g['route']=='retrieval' else vlm_gps;cpugps=c['retrieval'] if c['route']=='retrieval' else vlm_gps
    assert vlm_gps is not None and np.isfinite(vlm_gps).all()
    values={'gpu_geocache':newgps,'gpu_retrieval':g['retrieval'],'paired_vlm':vlm_gps,'frozen_geocache':oldgps,'cpu_fresh_geocache':cpugps}
    for key,gps in values.items():errors[key].append(distance(gps,y))
    assert math.isclose(errors['frozen_geocache'][-1],f['errors_km']['geocache'],abs_tol=1e-8,rel_tol=1e-9)
    assert math.isclose(errors['paired_vlm'][-1],f['errors_km']['vlm'],abs_tol=1e-8,rel_tol=1e-9)
    final_changed+=newgps!=oldgps
    if g['route']==f['route']=='retrieval' and g['retrieval']!=f['predictions']['retrieval']:frozen_retrieval_accepted_changed+=1
   err={k:np.asarray(v) for k,v in errors.items()}
   accuracy={key:rates(v) for key,v in err.items()}
   paired_counts={str(radius):{'both_correct':int(np.sum((err['gpu_geocache']<=radius)&(err['frozen_geocache']<=radius))),'new_correct_old_wrong':int(np.sum((err['gpu_geocache']<=radius)&(err['frozen_geocache']>radius))),'new_wrong_old_correct':int(np.sum((err['gpu_geocache']>radius)&(err['frozen_geocache']<=radius))),'both_wrong':int(np.sum((err['gpu_geocache']>radius)&(err['frozen_geocache']>radius)))} for radius in RADII}
   report['datasets'][ds]={'queries':n,'query_embeddings_shape':[n,2304],'depth':depth,'frozen_thresholds_preserved':sorted({f['threshold'] for f in frozen}),'saved_vlm_answers_reused':n,'all_query_identity_and_array_checks_passed':True,'reference_chunks':len(chunks),'cpu_difference_counts':dict(cc),'cpu_mismatch_queries':len(mismatchrows),'cpu_deep_score_max_abs_difference':rec['deep_score_max_abs_difference'],'cpu_accepted_retrieval_coordinate_changes':accepted_retrieval_coordinate_changes,'cpu_final_geocache_prediction_changes':geocache_fresh_difference,'frozen_difference_counts':dict(fc),'frozen_mismatch_queries':len(frozenmismatch),'frozen_final_geocache_prediction_changes':final_changed,'frozen_both_accepted_coordinate_changes':frozen_retrieval_accepted_changed,'gpu_retrieval_count':sum(g['route']=='retrieval' for g in records),'cpu_retrieval_count':sum(g['route']=='retrieval' for g in cpurecords),'frozen_retrieval_count':sum(g['route']=='retrieval' for g in frozen),'sample_batch_shape_order_changes':shape_changes,'sample_route_changes_all_repeats':all_sample_route_changes,'eligibility':eligibility,'filtering':{'all_top20_complete':True,'queries_with_own_exclusion':sum(g['deep_own_exclusions']>0 for g in records),'queries_with_photographer_exclusion':sum(g['deep_photographer_exclusions']>0 for g in records),'max_own_exclusions':max(g['deep_own_exclusions'] for g in records),'max_photographer_exclusions':max(g['deep_photographer_exclusions'] for g in records)},'accepted_retrieval_at_25km':{'count':sum(g['route']=='retrieval' for g in records),'errors':sum(g['route']=='retrieval' and distance(g['retrieval'],y)>25 for g,y in zip(records,truth))},'accuracy_fixed_policy_saved_vlm_replay':accuracy,'paired_gpu_vs_frozen_accuracy_counts':paired_counts}
 assert total_batches==6208 and matched_comparisons==54*256
 report['conditions_checked']=54;report['batches_checked']=total_batches;report['matched_per_photo_comparisons']=matched_comparisons;report['matched_cost_eligibility_independently_reconciled']=True
 out.write_text(json.dumps(report,indent=2)+'\n')
 with out.with_name('accuracy.csv').open('w',newline='') as stream:
  writer=csv.DictWriter(stream,fieldnames=['dataset','model','radius_km','correct','total','accuracy']);writer.writeheader()
  for ds,data in report['datasets'].items():
   for model,rr in data['accuracy_fixed_policy_saved_vlm_replay'].items():
    for radius,values in rr.items():writer.writerow({'dataset':ds,'model':model,'radius_km':radius,**values})
 print(json.dumps({'status':'passed','datasets':{k:{x:v[x] for x in ['queries','cpu_difference_counts','frozen_difference_counts','frozen_final_geocache_prediction_changes','gpu_retrieval_count','sample_route_changes_all_repeats']} for k,v in report['datasets'].items()},'conditions':54,'batches':6208,'matched_per_photo_comparisons':matched_comparisons},indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--job',type=Path,required=True);p.add_argument('--cpu-archive',type=Path,required=True);p.add_argument('--embedding-archive',type=Path,required=True);p.add_argument('--vlm-archive',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();main(a.job,a.cpu_archive,a.embedding_archive,a.vlm_archive,a.out)
