"""Reads the number of people enrolled or randomised from a trial abstract.
read(text) returns (number or None, reason, quoted words)."""
import re,html
UNITS={w:i for i,w in enumerate('zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split())}
TENS={w:10*(i+2) for i,w in enumerate('twenty thirty forty fifty sixty seventy eighty ninety'.split())}
W='(?:'+'|'.join(list(UNITS)[1:]+list(TENS)+['hundred','thousand'])+')'
WORDNUM=re.compile(r'\b'+W+r'(?:[\s-]+(?:and\s+)?'+W+r')*\b',re.I)
def word_value(s):
    total=cur=0
    for w in re.findall(r'[a-z]+',s.lower()):
        if w in UNITS: cur+=UNITS[w]
        elif w in TENS: cur+=TENS[w]
        elif w=='hundred': cur=(cur or 1)*100
        elif w=='thousand': total+=(cur or 1)*1000; cur=0
    return total+cur
MONTH='(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)'
def clean(t):
    t=re.sub(r'<[^>]+>',' ',html.unescape(t)); t=re.sub(r'[\u2009\u202f\u00a0\u2002\u2003]',' ',t).replace('\u00b7','.').replace('\u2011','-')
    t=WORDNUM.sub(lambda m:str(word_value(m.group())) if word_value(m.group())>=10 else m.group(),t)
    t=re.sub(r'(?<=\d),(?=\d{3}\b)','',t); t=re.sub(r'\b(\d{1,3}) (\d{3})(?= (?:patients|participants|subjects|adults|children|women|men|people|individuals))',r'\1\2',t)
    t=re.sub(r'\b'+MONTH+r'\.?\s+(?:\d{1,2},?\s+)?(?:19|20)\d\d\b','DATE',t); t=re.sub(r'\b(?:in|from|since|between|and|to|until)\s+(?:19|20)\d\d\b','DATE',t,flags=re.I)
    return re.sub(r'\s+',' ',t)
NUM=r'(?<![\d.,/=<>-])(\d{1,6})(?![\d%]|\.\d|\s*%|-)'
NOUN=r'(?:patients?|participants?|subjects?|adults?|children|women|men|volunteers?|individuals?|people|persons?|infants?|neonates|newborns?|adolescents?|students?|cases|veterans|smokers|mothers|families|couples|pairs|dyads|eyes|females|males|survivors|residents|athletes|nurses|caregivers|parturients|girls|boys)'
FILL=lambda n:r'(?:[^\s.;:]+\s+){0,%d}?'%n
ACT=r'(?:enrol+ed|randomi[sz]ed|randomly\s+(?:assigned|allocated|divided|distributed)|recruited|(?:underwent|received)\s+randomi[sz]ation)'
# A count that belongs to one treatment arm is skipped: 'N women in the placebo group', 'N patients received ...'.
ARM=re.compile(r'^[^.;]{0,60}?\b(?:group|arm|received|were\s+given|(?:assigned|allocated|randomi[sz]ed)\s+to\s+(?:the\s+)?[^.;,]{0,40}?(?:,|and)\s*\d)\b|^\s*(?:in|to)\s+(?:the\s+)?each',re.I)
TIERS=[('enrolled or randomised',[NUM+r'\s+'+FILL(7)+NOUN+r'\s+(?:'+FILL(9)+r'(?:were|was|being)\s+(?:subsequently\s+|then\s+|prospectively\s+)?)?'+ACT,r'\b'+ACT+r'\s+(?:a\s+total\s+of\s+)?'+NUM+r'\s+'+FILL(6)+NOUN]),
 ('total or included',[r'\btotal\s+of\s+'+NUM+r'\s+'+FILL(6)+NOUN,NUM+r'\s+'+FILL(6)+NOUN+r'\s+'+FILL(4)+r'(?:included|participated|completed|took\s+part)',r'\bincluded\s+'+NUM+r'\s+'+FILL(6)+NOUN]),
 ('only count of people',[NUM+r'\s+(?:(?!of\b|based\b)[^\s.;:]+\s+){0,4}?'+NOUN]),
 ('single n =',[r'\bn\s*=\s*(\d{1,6})\b'])]
# Fallback phrasings. Tried only when every tier above finds nothing, so a number found above never changes.
MORE_NOUN=r'(?:'+NOUN+r'|outpatients?|inpatients?|workers?|employees|officers|soldiers|seniors|pregnancies|households)\b'
# 'screened', 'invited' and 'approached' are left out on purpose: they are not enrolment.
MORE_ACT=r'(?:enrol+ed|randomi[sz]ed|recruited|included|consented|registered|enlisted|allocated|assigned|entered\s+(?:the|this)\s+(?:study|trial)|agreed\s+to\s+(?:participate|take\s+part)|studied)\b'
# A planned or required size is not the number enrolled.
NOT_PLANNED=r'(?<!required )(?<!planned )(?<!target )(?<!calculated )(?<!estimated )(?<!minimum )'
MORE=[
 # 'Sample size: 120', 'enrolment was 120', 'the number of participants was 120'
 r'\b'+NOT_PLANNED+r'(?:sample(?:\s+size)?|(?:total\s+)?enrol+ment|number\s+of\s+(?:patients|participants|subjects)(?:\s+(?:enrol+ed|randomi[sz]ed|included|recruited))?)\s*(?:was|of|:|=)\s*'+NUM+r'\b(?!(?:\s+(?:patients|participants|subjects))?\s+(?:(?:(?:was|were|is|would\s+be)\s+)?(?:required|needed|calculated|planned|estimated)|to\s+detect))',
 # 'the sample consisted of 120 nurses', 'a sample of 120 workers', 'data from 120 outpatients'
 r'\b(?:consist(?:ed|ing|s)\s+of|compris(?:ed|ing|es)(?:\s+of)?|(?:a\s+(?:convenience\s+|random\s+)?sample|a\s+cohort|a\s+series|data)\s+(?:of|from|on))\s+'+NUM+r'\s+'+FILL(5)+MORE_NOUN,
 # '120 outpatients agreed to participate', '120 nurses were studied'
 NUM+r'\s+'+FILL(5)+MORE_NOUN+r'\s+(?:(?:were|was|have\s+been)\s+)?'+MORE_ACT,
 # 'we enlisted 120 workers', 'the trial registered 120 people'
 r'\b(?:enrol+ed|randomi[sz]ed|recruited|enlisted|registered|studied|allocated|assigned)\s+(?:a\s+total\s+of\s+)?'+NUM+r'\s+'+FILL(5)+MORE_NOUN,
 # 'Participants were 120 nurses'
 r'\b(?:participants|subjects)\s+were\s+'+NUM+r'\s+'+FILL(5)+MORE_NOUN,
]
TIERS.append(('other phrasing for people',MORE))
def read(text):
    t=clean(text)
    for name,pats in TIERS:
        hits=[(int(m.group(1)),m.group(0)) for p in pats for m in re.finditer(p,t,re.I) if int(m.group(1))>=5 and not ('people' in name and ARM.search(t[m.end():m.end()+110]))]
        nums=sorted({n for n,_ in hits})
        if len(nums)==1: return nums[0],name,hits[0][1]
        if len(nums)>1: return None,'more than one number: '+' / '.join(map(str,nums)),hits[0][1]
    return None,'no number found',''
