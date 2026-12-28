"""Score a completed run. The production runner never imports this file or the answer key."""
import json, sys, re, statistics, hashlib
from pathlib import Path
def load(f):return json.loads(Path(f).read_text())
base=Path(__file__).resolve().parent
def score(folder):
    folder=Path(folder)
    meta=load(folder/'proof.json')
    if meta['mode']!='local':
        raise ValueError('Refusing to score test data')
    original=load(folder/'input.json')
    expected=load(base/'answers.json')
    key=next(key for key in expected if load(base.parent/'examples'/(key+'.json'))==original)
    gold=expected[key]
    for entry in meta['inputs']+meta['outputs']:
        assert hashlib.sha256((folder/entry['name']).read_bytes()).hexdigest()==entry['sha256']
    plan=load(folder/'week.json')
    votes=load(folder/'votes.json')
    assert len(votes)==len(plan['rows'])==len(gold)
    trials={'last_clock':[],'one_pass':[],'guarded':[]}
    details=[]
    for a,v in zip(plan['rows'],votes):
        assert a['id']==v['id']
        note=a['notes'][v['source']][1] if v['source'] is not None else ''
        times=re.findall(r'(?<!\d)([01]?\d|2[0-3])[:：]([0-5]\d)(?!\d)',note)
        last=f'{int(times[-1][0]):02}:{times[-1][1]}' if times else 'ask'
        single=v['passes'][0]['choice'] if v['passes'] else 'ask'
        truth=gold[a['id']]
        data={'last_clock':last,'one_pass':single or 'ask','guarded':a['decision']}
        for method,choice in data.items():trials[method].append((choice,truth))
        details.append({'id':a['id'],'truth':truth,**data,'reason':a['reason'],'second':v['passes'][1]['choice'] if len(v['passes'])>1 else None})
    for method,results in trials.items():
        matched=[x==y for x,y in results]
        trials[method]={
         'exact':sum(matched),
         'correct_actions':sum(x==y and x!='ask' for x,y in results),
         'incorrect_actions':sum(x!=y and x!='ask' for x,y in results),
         'extra_deferrals':sum(x=='ask' and y!='ask' for x,y in results),
         'flagged':sum(x=='ask' for x,y in results)}
        if key=='challenge':
            trials[method]['both_correct']=sum(a and b for a,b in zip(matched[::2],matched[1::2]))
    records=[p for v in votes for p in v['passes']]
    times=[p['ms'] for p in records]
    return {'fixture':key,'n':len(votes),'answerable':sum(v!='ask' for v in gold.values()),
            'inferred_notes':sum(bool(v['passes']) for v in votes),'calls':len(records),
            'median_call_ms':statistics.median(times),'elapsed_ms':meta['elapsedMs'],
            'prompt_tokens':sum(r['promptTokens'] for r in records),'output_tokens':sum(r['completionTokens'] for r in records),
            'invalid':sum(p['choice'] is None for p in records),'methods':trials,'details':details}
if __name__=='__main__':
    result=[score(p) for p in sys.argv[1:]]
    print(json.dumps(result,ensure_ascii=False,indent=2))
