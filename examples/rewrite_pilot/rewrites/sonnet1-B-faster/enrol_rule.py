"""Reads the number of people enrolled or randomised from a trial abstract.
read(text) returns (number or None, reason, quoted words)."""
import re,html
UNITS={w:i for i,w in enumerate('zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split())}
TENS={w:10*(i+2) for i,w in enumerate('twenty thirty forty fifty sixty seventy eighty ninety'.split())}
W='(?:'+'|'.join(list(UNITS)[1:]+list(TENS)+['hundred','thousand'])+')'
# Matching is done on a lower-cased copy of the text without re.I, which is much
# faster. fold() keeps every position, so spans apply to the original text too.
ODD=str.maketrans('\u017f\u0131\u0130\u212a','siik')
def fold(t):
    return t.lower() if t.isascii() else t.translate(ODD).lower()
# The lookaheads list the possible first letters. They do not change what
# matches; they let the engine reject most positions without trying every word.
WORDNUM=re.compile(r'\b(?=[efhnost])'+W+r'(?:[\s-]+(?:and\s+)?'+W+r')*\b')
def word_value(s):
    total=cur=0
    for w in re.findall(r'[a-z]+',s.lower()):
        if w in UNITS: cur+=UNITS[w]
        elif w in TENS: cur+=TENS[w]
        elif w=='hundred': cur=(cur or 1)*100
        elif w=='thousand': total+=(cur or 1)*1000; cur=0
    return total+cur
MONTH='(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)'
MONTHS=('Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec')
TAG=re.compile(r'<[^>]+>')
SPACES=re.compile(r'[\u2009\u202f\u00a0\u2002\u2003]')
COMMA=re.compile(r',(?<=\d,)(?=\d{3}\b)')
COUNTED=r'(?= (?:patients|participants|subjects|adults|children|women|men|people|individuals))'
SPACED=re.compile(r'\b(\d{1,3}) (\d{3})'+COUNTED)
# Begins with a space, so it is found quickly; SPACED is run only if this matches.
HAS_SPACED=re.compile(r' \d{3}'+COUNTED)
MDATE=re.compile(r'\b(?=[JFMASOND])'+MONTH+r'\.?\s+(?:\d{1,2},?\s+)?(?:19|20)\d\d\b')
YDATE=re.compile(r'\b(?=[ifsbatu])(?:in|from|since|between|and|to|until)\s+(?:19|20)\d\d\b')
DIGITS=re.compile(r'\d+')
def _replace(pattern,t,new):
    # Like pattern.sub with re.I: find on the folded copy, rewrite the original.
    out=[]; end=0
    for m in pattern.finditer(fold(t)):
        out+=[t[end:m.start()],new(t[m.start():m.end()])]
        end=m.end()
    if not out: return t
    return ''.join(out)+t[end:]
def _digits(s):
    v=word_value(s)
    return str(v) if v>=10 else s
def clean(t):
    # Each step is skipped when the text cannot contain anything for it to do.
    if '&' in t: t=html.unescape(t)
    if '<' in t: t=TAG.sub(' ',t)
    if not t.isascii(): t=SPACES.sub(' ',t).replace('\u00b7','.').replace('\u2011','-')
    t=_replace(WORDNUM,t,_digits)
    if ',' in t: t=COMMA.sub('',t)
    if HAS_SPACED.search(t): t=SPACED.sub(r'\1\2',t)
    if '19' in t or '20' in t:
        if any(month in t for month in MONTHS): t=MDATE.sub('DATE',t)
        t=_replace(YDATE,t,lambda s:'DATE')
    # Collapse runs of whitespace to one space, keeping one at either end.
    s=' '.join(t.split())
    if t[:1].isspace(): s=' '+s
    if t[-1:].isspace() and s!=' ': s+=' '
    return s
NUM=r'(?<![\d.,/=<>-])(\d{1,6})(?![\d%]|\.\d|\s*%|-)'
NOUN=r'(?:patients?|participants?|subjects?|adults?|children|women|men|volunteers?|individuals?|people|persons?|infants?|neonates|newborns?|adolescents?|students?|cases|veterans|smokers|mothers|families|couples|pairs|dyads|eyes|females|males|survivors|residents|athletes|nurses|caregivers|parturients|girls|boys)'
FILL=lambda n:r'(?:[^\s.;:]+\s+){0,%d}?'%n
ACT=r'(?:enrol+ed|randomi[sz]ed|randomly\s+(?:assigned|allocated|divided|distributed)|recruited|(?:underwent|received)\s+randomi[sz]ation)'
# A count that belongs to one treatment arm is skipped: 'N women in the placebo group', 'N patients received ...'.
ARM=re.compile(r'^[^.;]{0,60}?\b(?:group|arm|received|were\s+given|(?:assigned|allocated|randomi[sz]ed)\s+to\s+(?:the\s+)?[^.;,]{0,40}?(?:,|and)\s*\d)\b|^\s*(?:in|to)\s+(?:the\s+)?each')
_c=re.compile
# A text with none of these has no NOUN in it.
NOUN_STEMS=('patient','participant','subject','adult','children','men','volunteer','individual','people','person','infant','neonate','newborn','adolescent','student','cases','veterans','smokers','mothers','families','couples','pairs','dyads','eyes','males','survivors','residents','athletes','nurses','caregivers','parturients','girls','boys')
HAS_ACT=_c(ACT)
# Each entry is (pattern, starts with the number, words one of which must be present).
# The first tier also needs an ACT, checked separately.
TIERS=[('enrolled or randomised',[(_c(NUM+r'\s+'+FILL(7)+NOUN+r'\s+(?:'+FILL(9)+r'(?:were|was|being)\s+(?:subsequently\s+|then\s+|prospectively\s+)?)?'+ACT),True,None),(_c(r'\b'+ACT+r'\s+(?:a\s+total\s+of\s+)?'+NUM+r'\s+'+FILL(6)+NOUN),False,None)]),
 ('total or included',[(_c(r'\btotal\s+of\s+'+NUM+r'\s+'+FILL(6)+NOUN),False,('total',)),(_c(NUM+r'\s+'+FILL(6)+NOUN+r'\s+'+FILL(4)+r'(?:included|participated|completed|took\s+part)'),True,('included','participated','completed','took')),(_c(r'\bincluded\s+'+NUM+r'\s+'+FILL(6)+NOUN),False,('included',))]),
 ('only count of people',[(_c(NUM+r'\s+(?:(?!of\b|based\b)[^\s.;:]+\s+){0,4}?'+NOUN),True,None)])]
N_EQUALS=_c(r'\bn\s*=\s*(\d{1,6})\b')
def _at_numbers(p,t,starts):
    # Same matches as p.finditer(t) for a pattern that begins with NUM: such a
    # match can only start at the first digit of a run, so try only those.
    end=0
    for s in starts:
        if s>=end:
            m=p.match(t,s)
            if m:
                end=m.end()
                yield m
def _answer(name,hits):
    nums=sorted({n for n,_ in hits})
    if len(nums)==1: return nums[0],name,hits[0][1]
    return None,'more than one number: '+' / '.join(map(str,nums)),hits[0][1]
def read(text):
    t=clean(text)
    low=fold(t)
    starts=[m.start() for m in DIGITS.finditer(low)]
    if not starts: return None,'no number found',''
    if any(stem in low for stem in NOUN_STEMS):
        for name,pats in TIERS:
            if name=='enrolled or randomised' and not HAS_ACT.search(low): continue
            arm=name=='only count of people'
            hits=[]
            for p,numbered,need in pats:
                if need is not None and not any(word in low for word in need): continue
                for m in (_at_numbers(p,low,starts) if numbered else p.finditer(low)):
                    n=int(m.group(1))
                    if n>=5 and not (arm and ARM.search(low[m.end():m.end()+110])): hits.append((n,t[m.start():m.end()]))
            if hits: return _answer(name,hits)
    if '=' in low:
        hits=[(int(m.group(1)),t[m.start():m.end()]) for m in N_EQUALS.finditer(low) if int(m.group(1))>=5]
        if hits: return _answer('single n =',hits)
    return None,'no number found',''
