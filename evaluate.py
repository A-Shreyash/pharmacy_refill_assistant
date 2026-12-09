"""Run expected/actual scenario evaluation and persist genuine evidence. Default: Gemma."""
import argparse, csv, json, platform, statistics, tempfile, time, importlib.metadata as md
from pathlib import Path
from pharmacy.backend import Pharmacy
from pharmacy.dialogue import Assistant
from pharmacy.nlu import GemmaNLU, RuleNLU
from tests.scenarios import CASES

def main():
    p=argparse.ArgumentParser(); p.add_argument('--nlu',choices=['gemma','rules'],default='gemma'); p.add_argument('--repeats',type=int,default=1); p.add_argument('--out',default='evidence'); a=p.parse_args()
    if a.repeats<1: p.error('repeats must be positive')
    out=Path(a.out); out.mkdir(parents=True,exist_ok=True); nlu=GemmaNLU() if a.nlu=='gemma' else RuleNLU()
    results=[]; transcripts=[]; durations=[]
    for repeat in range(1,a.repeats+1):
        for sid,title,turns in CASES:
            with tempfile.TemporaryDirectory() as tmp:
                backend=Pharmacy(Path(tmp)/'db.sqlite'); bot=Assistant(backend,nlu); lines=[f'## {sid} | {title} | run {repeat}']; ok=True; actuals=[]
                for message,expected,count in turns:
                    if message=='@fail': backend.fail_next=True; lines.append('[Test harness injects one write failure]'); continue
                    if message=='@stock_change':
                        with backend.connect() as db: db.execute('UPDATE prescriptions SET stock=4 WHERE id=?',('RX1001',))
                        lines.append('[Test harness changes stock to 4]'); continue
                    start=time.perf_counter(); actual=bot.turn(message); elapsed=(time.perf_counter()-start)*1000; durations.append(elapsed)
                    writes=len(backend.requests()); passed=expected in actual and writes==count; ok &= passed
                    lines.extend([f'User: {message}',f'Assistant: {actual}',f'Expected contains: {expected} | writes expected/actual: {count}/{writes} | {"PASS" if passed else "FAIL"}'])
                    actuals.append({'user':message,'expected':expected,'actual':actual,'expected_writes':count,'actual_writes':writes,'passed':passed,'latency_ms':round(elapsed,3)})
                lines.append('Backend records: '+json.dumps(backend.requests(),sort_keys=True)); transcripts.append('\n'.join(lines)); results.append({'run':repeat,'id':sid,'title':title,'passed':ok,'turns':actuals,'requests':backend.requests()})
                print(f'{sid} {title}: {"PASS" if ok else "FAIL"}')
    versions={}
    for pkg in ('torch','transformers','streamlit'):
        try: versions[pkg]=md.version(pkg)
        except md.PackageNotFoundError: versions[pkg]='not installed'
    meta={'mode':a.nlu,'python':platform.python_version(),'platform':platform.platform(),'packages':versions,'repeats':a.repeats,'scenarios':len(results),'passed':sum(r['passed'] for r in results),'turns':len(durations),'mean_turn_ms':statistics.mean(durations),'median_turn_ms':statistics.median(durations),'p95_turn_ms':sorted(durations)[max(0,__import__('math').ceil(.95*len(durations))-1)],'model':getattr(nlu,'model_id',None),'revision':getattr(nlu,'revision',None),'resolved_revision':getattr(getattr(getattr(nlu,'model',None),'config',None),'_commit_hash',None),'dtype':str(getattr(nlu,'dtype',None)),'device':getattr(nlu,'device',None),'quantization':'none','batch_size':1,'max_new_tokens':96 if a.nlu=='gemma' else None,'sampling':False}
    stem=out/a.nlu
    stem.with_suffix('.json').write_text(json.dumps({'metadata':meta,'results':results},indent=2)); stem.with_name(stem.name+'_transcripts.txt').write_text('NLU MODE: '+a.nlu+'\n\n'+'\n\n'.join(transcripts))
    with stem.with_suffix('.csv').open('w',newline='') as f:
        w=csv.writer(f); w.writerow(['run','id','title','passed','turns','writes']); w.writerows([r['run'],r['id'],r['title'],r['passed'],len(r['turns']),len(r['requests'])] for r in results)
    print(json.dumps(meta,indent=2)); return 0 if meta['passed']==meta['scenarios'] else 1
if __name__=='__main__': raise SystemExit(main())
