"""Reads the number of people enrolled or randomised from a trial abstract.
read(text) returns (number or None, reason, quoted words)."""
import re,html
# A word's position gives its value: one to nineteen, then the tens.
WORDS='one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety'.split()
W='(?:'+'|'.join(WORDS+['hundred','thousand'])+')'
MONTH='(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)'
def digits(m):
    total=cur=0
    for w in re.findall('[a-z]+',m[0].lower()):
        if w=='hundred': cur=(cur or 1)*100
        elif w=='thousand': total+=(cur or 1)*1000; cur=0
        elif w in WORDS: i=WORDS.index(w)+1; cur+=i if i<20 else 10*(i-18)
    return str(total+cur) if total+cur>=10 else m[0]
def clean(t):
    t=re.sub('<[^>]+>',' ',html.unescape(t))
    t=re.sub('[\u2009\u202f\u00a0\u2002\u2003]',' ',t).replace('\u00b7','.').replace('\u2011','-')
    t=re.sub(rf'(?i)\b{W}(?:[\s-]+(?:and\s+)?{W})*\b',digits,t)
    t=re.sub(r'(?<=\d),(?=\d{3}\b)','',t)
    t=re.sub(r'\b(\d{1,3}) (\d{3})(?= (?:patients|participants|subjects|adults|children|women|men|people|individuals))',r'\1\2',t)
    t=re.sub(rf'\b{MONTH}\.?\s+(?:\d{{1,2}},?\s+)?(?:19|20)\d\d\b','DATE',t)
    t=re.sub(r'(?i)\b(?:in|from|since|between|and|to|until)\s+(?:19|20)\d\d\b','DATE',t)
    return re.sub(r'\s+',' ',t)
NUM=r'(?<![\d.,/=<>-])(\d{1,6})(?![\d%]|\.\d|\s*%|-)\s+'
NOUN=r'(?:(?:patient|participant|subject|adult|volunteer|individual|person|infant|newborn|adolescent|student)s?|(?:case|veteran|smoker|mother|couple|pair|dyad|female|male|survivor|resident|athlete|nurse|caregiver|parturient|girl|boy)s|children|women|men|people|neonates|families|eyes)'
ACT=r'(?:enrol+ed|randomi[sz]ed|randomly\s+(?:assigned|allocated|divided|distributed)|recruited|(?:underwent|received)\s+randomi[sz]ation)'
def fill(n): return r'(?:[^\s.;:]+\s+){0,%d}?'%n
COUNT=NUM+fill(6)+NOUN
TIERS={
 'enrolled or randomised':[NUM+fill(7)+NOUN+r'\s+(?:'+fill(9)+r'(?:were|was|being)\s+(?:(?:subsequently|then|prospectively)\s+)?)?'+ACT, rf'\b{ACT}\s+(?:a\s+total\s+of\s+)?{COUNT}'],
 'total or included':[r'\btotal\s+of\s+'+COUNT, COUNT+r'\s+'+fill(4)+r'(?:included|participated|completed|took\s+part)', r'\bincluded\s+'+COUNT],
 'only count of people':[NUM+r'(?:(?!of\b|based\b)[^\s.;:]+\s+){0,4}?'+NOUN],
 'single n =':[r'\bn\s*=\s*(\d{1,6})\b']}
# A count belonging to one treatment arm is skipped: 'N women in the placebo group', 'N patients received ...'.
ARM=r'(?i)^[^.;]{0,60}?\b(?:group|arm|received|were\s+given|(?:assigned|allocated|randomi[sz]ed)\s+to\s+(?:the\s+)?[^.;,]{0,40}?(?:,|and)\s*\d)\b|^\s*(?:in|to)\s+(?:the\s+)?each'
def read(text):
    t=clean(text)
    for name,pats in TIERS.items():
        hits=[(int(m[1]),m[0]) for p in pats for m in re.finditer(p,t,re.I)
              if int(m[1])>=5 and not (name=='only count of people' and re.search(ARM,t[m.end():m.end()+110]))]
        if hits:
            nums=sorted({n for n,_ in hits})
            if len(nums)==1: return nums[0],name,hits[0][1]
            return None,'more than one number: '+' / '.join(map(str,nums)),hits[0][1]
    return None,'no number found',''
