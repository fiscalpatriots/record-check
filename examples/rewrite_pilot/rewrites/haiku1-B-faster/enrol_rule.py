"""Reads the number of people enrolled or randomised from a trial abstract.
read(text) returns (number or None, reason, quoted words)."""
import re,html
UNITS={w:i for i,w in enumerate('zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split())}
TENS={w:10*(i+2) for i,w in enumerate('twenty thirty forty fifty sixty seventy eighty ninety'.split())}
W='(?:'+'|'.join(list(UNITS)[1:]+list(TENS)+['hundred','thousand'])+')'
WORDNUM=re.compile(r'\b'+W+r'(?:[\s-]+(?:and\s+)?'+W+r')*\b',re.I)
WORD_TOKEN=re.compile(r'[a-z]+')
def word_value(s):
    total=cur=0
    for w in WORD_TOKEN.findall(s.lower()):
        if w in UNITS: cur+=UNITS[w]
        elif w in TENS: cur+=TENS[w]
        elif w=='hundred': cur=(cur or 1)*100
        elif w=='thousand': total+=(cur or 1)*1000; cur=0
    return total+cur
def _spell_to_digits(m):
    # Compute the value once per match (the original computed it twice).
    v=word_value(m.group())
    return str(v) if v>=10 else m.group()
MONTH='(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)'
TAG=re.compile(r'<[^>]+>')
ODD_SPACES=re.compile(r'[\u2009\u202f\u00a0\u2002\u2003]')
RUN_SPACES=re.compile(r'\s+')
THOUSANDS_COMMA=re.compile(r'(?<=\d),(?=\d{3}\b)')
THOUSANDS_SPACE=re.compile(r'\b(\d{1,3}) (\d{3})(?= (?:patients|participants|subjects|adults|children|women|men|people|individuals))')
DATE_MONTH=re.compile(r'\b'+MONTH+r'\.?\s+(?:\d{1,2},?\s+)?(?:19|20)\d\d\b')
DATE_PREP=re.compile(r'\b(?:in|from|since|between|and|to|until)\s+(?:19|20)\d\d\b',re.I)
def clean(t):
    t=TAG.sub(' ',html.unescape(t))
    t=ODD_SPACES.sub(' ',t).replace('\u00b7','.').replace('\u2011','-')
    t=WORDNUM.sub(_spell_to_digits,t)
    t=THOUSANDS_COMMA.sub('',t)
    t=THOUSANDS_SPACE.sub(r'\1\2',t)
    t=DATE_MONTH.sub('DATE',t)
    t=DATE_PREP.sub('DATE',t)
    return RUN_SPACES.sub(' ',t)
NUM=r'(?<![\d.,/=<>-])(\d{1,6})(?![\d%]|\.\d|\s*%|-)'
NOUN=r'(?:patients?|participants?|subjects?|adults?|children|women|men|volunteers?|individuals?|people|persons?|infants?|neonates|newborns?|adolescents?|students?|cases|veterans|smokers|mothers|families|couples|pairs|dyads|eyes|females|males|survivors|residents|athletes|nurses|caregivers|parturients|girls|boys)'
FILL=lambda n:r'(?:[^\s.;:]+\s+){0,%d}?'%n
ACT=r'(?:enrol+ed|randomi[sz]ed|randomly\s+(?:assigned|allocated|divided|distributed)|recruited|(?:underwent|received)\s+randomi[sz]ation)'
ARM=re.compile(r'^[^.;]{0,60}?\b(?:group|arm|received|were\s+given|(?:assigned|allocated|randomi[sz]ed)\s+to\s+(?:the\s+)?[^.;,]{0,40}?(?:,|and)\s*\d)\b|^\s*(?:in|to)\s+(?:the\s+)?each',re.I)
TIERS=[('enrolled or randomised',[NUM+r'\s+'+FILL(7)+NOUN+r'\s+(?:'+FILL(9)+r'(?:were|was|being)\s+(?:subsequently\s+|then\s+|prospectively\s+)?)?'+ACT,r'\b'+ACT+r'\s+(?:a\s+total\s+of\s+)?'+NUM+r'\s+'+FILL(6)+NOUN]),
 ('total or included',[r'\btotal\s+of\s+'+NUM+r'\s+'+FILL(6)+NOUN,NUM+r'\s+'+FILL(6)+NOUN+r'\s+'+FILL(4)+r'(?:included|participated|completed|took\s+part)',r'\bincluded\s+'+NUM+r'\s+'+FILL(6)+NOUN]),
 ('only count of people',[NUM+r'\s+(?:(?!of\b|based\b)[^\s.;:]+\s+){0,4}?'+NOUN]),
 ('single n =',[r'\bn\s*=\s*(\d{1,6})\b'])]
# Patterns are compiled once, at import time, with the same flags as before.
COMPILED=[(name,[re.compile(p,re.I) for p in pats]) for name,pats in TIERS]
# Any number in the output needs a digit, and digits only come from the text
# itself or from spelled-out number words, so this check cannot skip a real match.
DIGIT_OR_NUMBER_WORD=re.compile(r'\d|'+WORDNUM.pattern,re.I)
def read(text):
    if not DIGIT_OR_NUMBER_WORD.search(text):
        return None,'no number found',''
    t=clean(text)
    for name,pats in COMPILED:
        check_arm='people' in name
        hits=[]
        for p in pats:
            for m in p.finditer(t):
                n=int(m.group(1))
                if n<5: continue
                if check_arm and ARM.search(t[m.end():m.end()+110]): continue
                hits.append((n,m.group(0)))
        nums=sorted({n for n,_ in hits})
        if len(nums)==1: return nums[0],name,hits[0][1]
        if len(nums)>1: return None,'more than one number: '+' / '.join(map(str,nums)),hits[0][1]
    return None,'no number found',''
