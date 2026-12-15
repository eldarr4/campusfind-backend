"""Run from repository root: python evaluate_ai.py [--delay 2].
Uses synthetic labeled cases and the actual production AI functions.
"""
import argparse
import json
import os
import time
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace
from statistics import mean

# Avoid sending evaluation alerts or touching the production database.
os.environ['MONITOR_ENABLED'] = 'false'
os.environ['TELEGRAM_BOT_TOKEN'] = ''
os.environ['TELEGRAM_CHAT_ID'] = ''
os.environ['DATABASE_URL'] = 'sqlite:///:memory:'

from app import ai, config, heuristics

LOCATIONS = ['Library', 'Cafeteria', 'Sports Hall', 'Building A']
# Ground truth is authored independently of the AI output.
NOTES = [
 ('lost black iPhone at Library yesterday', 'electronics', 'lost', 'Library', 1),
 ('found white earbuds at Cafeteria today', 'electronics', 'found', 'Cafeteria', 0),
 ('lost my passport at Building A today', 'documents', 'lost', 'Building A', 0),
 ('found a student ID at Library yesterday', 'documents', 'found', 'Library', 1),
 ('lost two silver keys at Sports Hall today', 'keys', 'lost', 'Sports Hall', 0),
 ('found a car key with red fob at Building A yesterday', 'keys', 'found', 'Building A', 1),
 ('lost a blue backpack at Library today', 'bags', 'lost', 'Library', 0),
 ('found a brown handbag at Cafeteria yesterday', 'bags', 'found', 'Cafeteria', 1),
 ('lost a green hoodie at Sports Hall today', 'clothing', 'lost', 'Sports Hall', 0),
 ('found a wool scarf at Building A yesterday', 'clothing', 'found', 'Building A', 1),
 ('lost my black wallet at Cafeteria today', 'accessories', 'lost', 'Cafeteria', 0),
 ('found round sunglasses at Sports Hall yesterday', 'accessories', 'found', 'Sports Hall', 1),
 ('lost a calculus textbook at Library today', 'books', 'lost', 'Library', 0),
 ('found a purple notebook at Building A yesterday', 'books', 'found', 'Building A', 1),
 ('lost a tennis ball at Sports Hall today', 'other', 'lost', 'Sports Hall', 0),
 ('found a small stuffed bear at Cafeteria yesterday', 'other', 'found', 'Cafeteria', 1),
]
# Each matching scenario contains a plausible distractor; None means no true match.
MATCHES = [
 ('electronics','black iPhone 13 cracked corner','black iPhone 13 cracked corner','white Samsung Galaxy',True),
 ('electronics','white AirPods blue case','white AirPods blue case','black wired headphones',True),
 ('keys','silver keys red star keyring','silver keys red star keyring','gold keys green fob',True),
 ('bags','blue backpack yellow patch','blue backpack yellow patch','black leather handbag',True),
 ('clothing','green hoodie dragon logo','green hoodie dragon logo','red wool coat',True),
 ('books','calculus textbook torn cover','calculus textbook torn cover','history textbook blue cover',True),
 ('accessories','black wallet silver clasp','brown umbrella','round sunglasses',False),
 ('documents','student ID Alice test label','passport Bob test label','driving license Carol test label',False),
 ('electronics','red laptop Lenovo','white phone Samsung','black USB cable',False),
 ('bags','purple backpack moon patch','red suitcase','green tote bag',False),
]

def item(i, kind, category, title, day, location_id=1):
    return SimpleNamespace(id=i,type=kind,category=category,title=title,description=title,
        date=day,location_id=location_id,location=SimpleNamespace(name=LOCATIONS[location_id-1]),location_detail='')

def pct(n,d):
    return f'{100*n/d:.1f}% ({n}/{d})' if d else 'N/A (0 cases)'

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--delay',type=float,default=2,help='Seconds between live requests')
    parser.add_argument('--offline',action='store_true',help='Dry run using fallback only')
    args=parser.parse_args()
    if args.delay < 0: parser.error('--delay must be nonnegative')
    if not args.offline and not ai.enabled(): parser.error('Set GEMINI_API_KEY in your local .env first.')
    if args.offline: config.GEMINI_API_KEY=''
    today=date.today()
    rows=[]
    for i,(note,cat,kind,loc,days) in enumerate(NOTES,1):
        expected={'category':cat,'type':kind,'locationName':loc,'date':(today-timedelta(days=days)).isoformat()}
        baseline=heuristics.cleanup(note,LOCATIONS)
        start=time.perf_counter()
        try:
            out=ai.cleanup(note,LOCATIONS)
            elapsed=time.perf_counter()-start
            checks={k:out.get(k)==v for k,v in expected.items()}
            valid=(isinstance(out.get('title'),str) and 0<len(out['title'])<=100 and isinstance(out.get('description'),str) and 0<len(out['description'])<=1000 and out.get('category') in ai.CATEGORIES and out.get('type') in ('lost','found',None) and out.get('locationName') in LOCATIONS+[None,''])
            row=dict(task='cleanup',case=i,input=note,expected=expected,output=out,source=out.get('source','unknown'),seconds=elapsed,checks=checks,valid=valid,correct=all(checks.values()) and valid,baseline_correct=all(baseline.get(k)==v for k,v in expected.items()))
        except Exception as exc:
            row=dict(task='cleanup',case=i,input=note,expected=expected,source='error',seconds=time.perf_counter()-start,correct=False,valid=False,checks={},error=type(exc).__name__,baseline_correct=all(baseline.get(k)==v for k,v in expected.items()))
        rows.append(row); print(f'Cleanup {i}: {row["source"]}, correct={row["correct"]}',flush=True)
        if not args.offline: time.sleep(args.delay)
    for i,(cat,title,a,b,has_match) in enumerate(MATCHES,1):
        lost=item(1,'lost',cat,title,today-timedelta(days=2))
        candidates=[item(2,'found',cat,a,today-timedelta(days=1)),item(3,'found',cat,b,today-timedelta(days=1))]
        # Reverse input order in alternating cases to reduce positional bias.
        if i%2==0: candidates.reverse()
        expected_id=2 if has_match else None
        def assess(scored):
            accepted=[r for r in scored if r[1]>=ai.MIN_MATCH_SCORE][:ai.MAX_MATCHES]
            return (accepted[0][0].id if accepted else None), {r[0].id for r in accepted}
        baseline=ai.score_candidates(lost,candidates,use_ai=False)
        expected_set={expected_id} if has_match else set()
        start=time.perf_counter()
        try:
            scored=ai.score_candidates(lost,candidates,use_ai=not args.offline)
            elapsed=time.perf_counter()-start
            top,accepted=assess(scored)
            sources={r[3] for r in scored}
            source=next(iter(sources)) if len(sources)==1 else ('empty' if not sources else 'mixed')
            valid=all(r[0].id in (2,3) and 0<=r[1]<=100 and bool(r[2]) for r in scored) and len({r[0].id for r in scored})==len(scored)
            row=dict(task='matching',case=i,input=title,candidates={2:a,3:b},expected_id=expected_id,top_id=top,accepted_ids=sorted(accepted),output=[dict(id=c.id,score=s,reason=r,source=src) for c,s,r,src in scored],source=source,seconds=elapsed,valid=valid,correct=accepted==expected_set and valid,top_correct=top==expected_id,baseline_correct=assess(baseline)[1]==expected_set)
        except Exception as exc:
            row=dict(task='matching',case=i,input=title,expected_id=expected_id,source='error',seconds=time.perf_counter()-start,correct=False,valid=False,top_correct=False,error=type(exc).__name__,baseline_correct=assess(baseline)[1]==expected_set)
        rows.append(row); print(f'Matching {i}: {row["source"]}, correct={row["correct"]}',flush=True)
        if not args.offline: time.sleep(args.delay)
    lines=['# AI Evaluation — CampusFind','',f'- Date: {today}',f'- Configured model: {config.GEMINI_MODEL}',f'- Mode: {"Offline dry run" if args.offline else "Live Gemini with production fallback"}',f'- Dataset: {len(NOTES)} listing notes and {len(MATCHES)} matching scenarios (synthetic, manually labeled).','', '## Method','', 'The evaluation calls the existing cleanup and score_candidates functions. Listing accuracy compares category, type, location and date with predetermined labels. Matching accuracy requires exactly the expected set of candidates above the production threshold; no-match cases must return no accepted candidates. A heuristic-only baseline is evaluated on the same dataset. Latency includes local processing and any network request, but excludes the configured delay. Validity checks cover selected structural rules, not factual faithfulness.','', '| Metric | Result |','|---|---|']
    def metric(label,value): lines.append(f'| {label} | {value} |')
    for task in ('cleanup','matching'):
        group=[r for r in rows if r['task']==task]; live=[r for r in group if r['source']=='gemini']
        metric(f'{task} end-to-end accuracy',pct(sum(r['correct'] for r in group),len(group)))
        metric(f'{task} Gemini-produced accuracy',pct(sum(r['correct'] for r in live),len(live)))
        metric(f'{task} heuristic baseline accuracy',pct(sum(r['baseline_correct'] for r in group),len(group)))
        metric(f'{task} Gemini-produced average latency',f'{mean(r["seconds"] for r in live):.3f} s' if live else 'N/A')
        if task=='cleanup':
            for field in ('category','type','locationName','date'):
                metric(f'Listing {field} accuracy (all cases)',pct(sum(r.get('checks',{}).get(field,False) for r in group),len(group)))
        else: metric('Matching top-result/no-match accuracy',pct(sum(r.get('top_correct',False) for r in group),len(group)))
    for source in ('gemini','fallback','error','empty','mixed','unknown'):
        metric(f'{source} result rate',pct(sum(r['source']==source for r in rows),len(rows)))
    metric('Selected output validity',pct(sum(r['valid'] for r in rows),len(rows)))
    lines += ['', '## Limitations','', 'Synthetic examples are not representative of all campus reports; several matches intentionally share exact identifying details. Results are for the hybrid production pipeline, including heuristic prefiltering and output repair, not raw Gemini alone. A Gemini source label can still include repaired fields. Empty results cannot establish the AI source. This test does not exercise database persistence, frontend behavior, or alert delivery. Review generated descriptions manually for invented details. Do not claim live Gemini performance from an offline run or if no Gemini results were produced.','', '## Why this approach','', 'Structured Gemini output can interpret unstructured student notes and compare identifying details, while the heuristic baseline keeps the application usable when the AI service is unavailable. This evaluation compares both approaches using the same labeled inputs.','', 'Detailed case-level outputs are saved in ai_evaluation_results.json.']
    prefix='offline_' if args.offline else ''
    Path(prefix+'AI_EVALUATION.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    Path(prefix+'ai_evaluation_results.json').write_text(json.dumps(dict(model=config.GEMINI_MODEL,date=str(today),offline=args.offline,results=rows),indent=2,ensure_ascii=False),encoding='utf-8')
    print('\n'+'\n'.join(lines))
    if not args.offline and not any(r['source']=='gemini' for r in rows):
        raise SystemExit('No Gemini-produced results: check model, key, quota and network. Report is not live AI evidence.')

if __name__=='__main__': main()
