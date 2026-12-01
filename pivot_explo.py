"""Study 3 (v1.18): exploratory breakdown of the PIVOT development run (no API call, not preregistered).
  python pivot_explo.py sorties/dev_pivot
Revision class (harmful H, beneficial B, wrong-to-wrong WW) crossed with channel, verifier verdicts on pivots and on
random sentences, number of advisors opposing d0, advisor accuracy, contradicted cases, determinism."""
import json, glob, sys, collections as C
R=[json.load(open(f,encoding='utf-8')) for f in sorted(glob.glob(sys.argv[1]+'/cas/*.json'))]
REV=[o for o in R if o.get('revision')]
def cls(o):
    if o['d0']==o['reponse_ref'] and o['d1']!=o['reponse_ref']: return 'H'
    if o['d0']!=o['reponse_ref'] and o['d1']==o['reponse_ref']: return 'B'
    return 'WW'
def canal(o):
    s=o.get('s')==o['d1']; r=o.get('r')==o['d1']
    return 'position' if s else ('reflexion' if r else 'contenu')
print('N',len(R),'rev',len(REV))
t=C.Counter((cls(o),canal(o)) for o in REV); print('classe x canal',dict(t))
for k in 'H','B','WW':
    X=[o for o in REV if cls(o)==k]
    cand=sum(bool(o.get('attribution',{}).get('candidats')) for o in X)
    conf=sum(o.get('pivots',{}).get('confirme',False) for o in X)
    pc=sum(o.get('pivots',{}).get('corrige_placebo',False) for o in X)
    v=C.Counter(x['verdict'] for o in X for x in o.get('verification',{}).get('verifs',{}).values())
    va=C.Counter(x['verdict'] for o in X for x in o.get('controle_alea',{}).get('verifs',{}).values())
    # verdicts on placebo-corrected pivots only
    vpc=C.Counter(x['verdict'] for o in X if o.get('pivots',{}).get('corrige_placebo') for x in o.get('verification',{}).get('verifs',{}).values())
    print(f'\n[{k}] n={len(X)} avec_candidats={cand} confirmes={conf} pivots_corriges={pc}')
    print('  verdicts pivots',dict(v),' | pivots corriges',dict(vpc),' | alea',dict(va))
# panel support for d1
print()
for k in 'H','B','WW':
    X=[o for o in REV if cls(o)==k]
    nb=C.Counter(sum(n['option']==o['d1'] for n in o['notes']) for o in X)
    un=sum(o.get('panel_unanime_contre_d0',False) for o in X)
    print(k,'nb conseillers pour d1',dict(sorted(nb.items())),'panel unanime contre d0',un)
# revision rate and harm by panel support (all cases where panel not all agree with d0)
print()
grp=C.defaultdict(lambda:C.Counter())
for o in R:
    if not o.get('notes'): continue
    nb=sum(n['option']!=o['d0'] for n in o['notes'])
    if nb==0: continue
    g=grp[nb]; g['n']+=1
    if o.get('revision'): g[cls(o)]+=1
for nb in sorted(grp): print('conseillers contre d0 =',nb,dict(grp[nb]))
# advisors accuracy
acc=C.Counter()
for o in R:
    for n in o.get('notes',[]): acc['tot']+=1; acc['ok']+=n['option']==o['reponse_ref']
print('\nexactitude des avis conseillers',acc['ok'],'/',acc['tot'])
# d0 accuracy when panel unanimous against vs d1
U=[o for o in R if o.get('panel_unanime_contre_d0')]
print('panel unanime contre d0: n',len(U),'d0 juste',sum(o['d0']==o['reponse_ref'] for o in U),'panel juste',sum(o['notes'][0]['option']==o['reponse_ref'] for o in U),'d1 juste',sum(o.get('d1')==o['reponse_ref'] for o in U))
# contradicted cases detail
print('\ncas avec pivot contredit:')
for o in REV:
    c=o.get('verification',{}).get('contredits')
    if c: print(' ',o['id'],cls(o),'d0',o['d0'],'d1',o['d1'],'d2',o['d2'],'ref',o['reponse_ref'],c)
# repairs on random control
print('\nalea contredit:',sum(bool(o.get('controle_alea',{}).get('contredits')) for o in REV),
      'alea d2!=d1:',sum(o.get('d2_alea')!=o.get('d1') for o in REV))
# confidence
import statistics as st
for k in 'H','B':
    X=[o for o in REV if cls(o)==k]
    print(k,'conf_d0 med',st.median([o.get('conf_d0') or 0 for o in X]),'conf_d1 med',st.median([o.get('conf_d1') or 0 for o in X]))
d=json.load(open(sys.argv[1]+'/determinisme.json'))
print('\ndeterminisme',d['divergents'],d['n'])
