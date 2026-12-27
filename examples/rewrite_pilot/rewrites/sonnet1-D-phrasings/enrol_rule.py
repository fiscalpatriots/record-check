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
# Further wordings, tried only when none of the tiers above finds a number, so
# they never change an answer those tiers give.
MORE_NOUN=r'(?:outpatients?|inpatients?|respondents?|seniors|toddlers|workers|employees|soldiers|officers|teachers|recipients|donors|members|players|drivers|prisoners|inmates|refugees|pupils|undergraduates|preschoolers)'
ANY_NOUN=r'(?:'+NOUN+'|'+MORE_NOUN+')'
MORE_ACT=r'(?:(?:were\s+|was\s+)?(?:entered\s+(?:into\s+)?(?:the|this)\s+(?:study|trial)|consented|agreed\s+to\s+(?:participate|take\s+part)|joined\s+(?:the|this)\s+(?:study|trial))|(?:were|was)\s+(?:registered|accrued|entered))'
MORE_TIERS=[('enrolled, other wording',[
  # '200 were randomised' (no noun)
  NUM+r'\s+(?:of\s+(?:them|these|whom)\s+)?(?:were|was)\s+(?:then\s+|subsequently\s+)?(?:enrol+ed|randomi[sz]ed|recruited|included)',
  NUM+r'\s+'+FILL(6)+ANY_NOUN+r'\s+'+MORE_ACT,
  r'\b(?:enrol+ed|randomi[sz]ed|recruited)\s+(?:a\s+total\s+of\s+)?'+NUM+r'\s+'+FILL(6)+MORE_NOUN,
  r'\b(?:registered|accrued|consented)\s+'+NUM+r'\s+'+FILL(6)+ANY_NOUN,
  r'\b(?:enrol+ment|recruitment|accrual)\s+(?:of|was|reached|totall?ed)\s+'+NUM,
  r'\b(?:enrol+ment|enrol+ed|randomi[sz]ed)\s*:\s*'+NUM]),
 ('sample size',[r'\bsample\s+(?:size\s+)?(?:of|was|consisted\s+of|comprised)\s+'+NUM]),
 ('only count, other noun',[NUM+r'\s+(?:(?!of\b|based\b)[^\s.;:]+\s+){0,4}?'+MORE_NOUN])]
# Wording before a number that makes it a target, not a count of people enrolled.
PLANNED=re.compile(r'\b(?:plan\w*|target\w*|aim\w*|requir\w*|need\w*|calculat\w*|estimat\w*|expect\w*|intend\w*|will|would|to\s+(?:enrol+|recruit|randomi[sz]e))\b',re.I)
# The same, when it follows the number: 'N ... was required'.
NEEDED=re.compile(r'^[^.;]{0,40}?\b(?:is|was|were|would\s+be)\s+(?:required|needed|planned|calculated|estimated|targeted)\b',re.I)
# 'N were randomised to placebo' counts one arm only.
ONE_ARM=re.compile(r'^\s+to\s+(?:(?:the\s+)?(?:placebo|control)\b|[^.;,]{0,40}?\b(?:group|arm)\b|[^.;]{0,60}?(?:,|\band)\s*\d)',re.I)
def read_more(t):
    for name,pats in MORE_TIERS:
        hits=[]
        for p in pats:
            for m in re.finditer(p,t,re.I):
                n=int(m.group(1)); after=t[m.end():m.end()+110]
                sentence=re.split(r'[.;]\s',t[:m.start(1)])[-1]
                if n<5 or PLANNED.search(sentence) or NEEDED.search(after) or ONE_ARM.search(after) or ARM.search(after): continue
                hits.append((n,m.group(0)))
        nums=sorted({n for n,_ in hits})
        if len(nums)==1: return nums[0],name,hits[0][1]
        if len(nums)>1: return None,'more than one number: '+' / '.join(map(str,nums)),hits[0][1]
    return None,'no number found',''
def read(text):
    t=clean(text)
    for name,pats in TIERS:
        hits=[(int(m.group(1)),m.group(0)) for p in pats for m in re.finditer(p,t,re.I) if int(m.group(1))>=5 and not ('people' in name and ARM.search(t[m.end():m.end()+110]))]
        nums=sorted({n for n,_ in hits})
        if len(nums)==1: return nums[0],name,hits[0][1]
        if len(nums)>1: return None,'more than one number: '+' / '.join(map(str,nums)),hits[0][1]
    return read_more(t)
