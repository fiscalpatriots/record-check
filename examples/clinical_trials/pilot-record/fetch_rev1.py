"""Draw trials and fetch linked abstracts, following PLAN-pilot-rev1.txt.
Usage: python -I fetch_rev1.py <year> <seed> <how many> <name>   Prints counts only, never an abstract."""
import sys,json,csv,random,re,time,urllib.request,urllib.parse,os
year,seed,want,name=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),sys.argv[4]
HERE=os.path.dirname(os.path.abspath(__file__)); RAW=os.path.join(HERE,'raw')
def get(u):
    for k in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0 (research script)'}),timeout=60) as r: return json.load(r)
        except Exception as e:
            err=e; time.sleep(3*(k+1))
    raise err
BAD=re.compile(r'protocol|rationale|design|secondary|post[ -]hoc|subgroup|pooled|follow-up|baseline|sub-?study|ancillary|exploratory',re.I)
frame,token,total=[],None,None
while True:
    q={'query.term':f'AREA[PrimaryCompletionDate]RANGE[{year}-01-01,{year}-12-31] AND AREA[StudyType]INTERVENTIONAL AND AREA[EnrollmentType]ACTUAL','filter.overallStatus':'COMPLETED','pageSize':1000,'countTotal':'true','fields':'NCTId,EnrollmentCount,EnrollmentType,StudyType,PrimaryCompletionDate,ReferencePMID,ReferenceType'}
    if token: q['pageToken']=token
    d=get('https://clinicaltrials.gov/api/v2/studies?'+urllib.parse.urlencode(q)); total=total or d.get('totalCount')
    for s in d['studies']:
        p=s['protocolSection']; e=p.get('designModule',{}).get('enrollmentInfo',{})
        refs=[r for r in p.get('referencesModule',{}).get('references',[]) if r.get('type') in('RESULT','DERIVED') and r.get('pmid')]
        if len(refs)==1 and e.get('type')=='ACTUAL' and e.get('count') is not None:
            frame.append((p['identificationModule']['nctId'],e['count'],refs[0]['pmid'],refs[0]['type']))
    token=d.get('nextPageToken')
    if not token: break
frame=sorted(set(frame)); n=len(frame); random.Random(seed).shuffle(frame)
kept,log=[],[]
for nct,count,pmid,typ in frame:
    if len(kept)>=want: break
    r=get('https://www.ebi.ac.uk/europepmc/webservices/rest/search?'+urllib.parse.urlencode({'query':f'EXT_ID:{pmid} AND SRC:MED','resultType':'core','format':'json'}))['resultList']['result']
    r=r[0] if r else {}; a=r.get('abstractText') or ''; types=' '.join(r.get('pubTypeList',{}).get('pubType',[]))
    why='' if r else 'not found'
    if not why and not a: why='no abstract'
    if not why and 'randomized controlled trial' not in types.lower(): why='publication type'
    if not why and nct.lower() not in a.lower(): why='trial number not in abstract'
    if not why and BAD.search(r.get('title','')): why='title word'
    log.append((nct,pmid,typ,why or 'KEPT'))
    if not why: kept.append(dict(order=len(kept)+1,trial=nct,pmid=pmid,registry_actual_enrolment=count,link=typ,title=r['title'],abstract=a))
    time.sleep(.15)
json.dump([{k:v for k,v in c.items() if k!='registry_actual_enrolment'} for c in kept],open(os.path.join(RAW,name+'-abstracts.json'),'w',encoding='utf-8'),ensure_ascii=False,indent=1)
with open(os.path.join(HERE,name+'-registry-rev1.csv'),'w',newline='',encoding='utf-8') as f:
    w=csv.writer(f); w.writerow(['order','trial','pmid','registry_actual_enrolment']); w.writerows([c['order'],c['trial'],c['pmid'],c['registry_actual_enrolment']] for c in kept)
with open(os.path.join(HERE,name+'-draw-log-rev1.csv'),'w',newline='',encoding='utf-8') as f:
    w=csv.writer(f); w.writerow(['trial','pmid','link_type','result']); w.writerows(log)
import collections
print(name,'registry records in query',total,'| with exactly one linked publication',n,'| looked at',len(log),'| kept',len(kept),'|',dict(collections.Counter(x[3] for x in log)))
