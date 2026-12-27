"""Reads the number of people enrolled or randomised from a trial abstract.
read(text) returns (number or None, reason, quoted words).

The text is tidied (clean), cut into sentences and words, and each counting phrase
is then found by stepping through the words. No phrase ever crosses a sentence."""
import re,html

# ---------- tidying the text ----------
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

# ---------- words and sentences ----------
# Longer spellings come first, because a word is matched by how it begins.
NOUNS=('patients patient participants participant subjects subject adults adult children women men volunteers volunteer '
       'individuals individual people persons person infants infant neonates newborns newborn adolescents adolescent '
       'students student cases veterans smokers mothers families couples pairs dyads eyes females males survivors '
       'residents athletes nurses caregivers parturients girls boys').split()
ODD_LETTERS=str.maketrans({'\u0130':'i','\u0131':'i','\u017f':'s'})
def low(s): return s.translate(ODD_LETTERS).lower()
def is_word_char(c): return c.isalnum() or c=='_'
def starts_word(s,i):
    """True if position i of s is not preceded by a letter, digit or underscore."""
    return i==0 or not is_word_char(s[i-1])

def sentences(t):
    """Lists of (position, word). A sentence ends after a word ending in . ; or :"""
    out=[[]]; pos=0
    for w in t.split(' '):
        if w:
            out[-1].append((pos,w))
            if w[-1] in '.;:': out.append([])
        pos+=len(w)+1
    return out

def word(s,i): return s[i][1] if i<len(s) else ''
def is_filler(w): return w!='' and not any(c in '.;:' for c in w)

def skip(s,i,most):
    """Yields i, i+1, ... : the places reachable by passing over up to `most` filler words."""
    yield i
    for j in range(i,i+most):
        if not is_filler(word(s,j)): return
        yield j+1

def noun_length(w):
    """Length of the people-noun that w begins with, or 0."""
    w=low(w)
    return next((len(n) for n in NOUNS if w.startswith(n)),0)
def is_noun(w): return low(w) in NOUNS

def enrolled_length(w):
    """Length of 'enroled', 'enrolled', ... at the start of w, or 0."""
    w=low(w)
    if not w.startswith('enro'): return 0
    i=4
    while i<len(w) and w[i]=='l': i+=1
    return i+2 if i>4 and w.startswith('ed',i) else 0

def action(s,i,start=0):
    """Is there an enrolment action at word i, from character `start`?
    Returns (last word, characters of it used) or None."""
    first=low(word(s,i)[start:]); nxt=low(word(s,i+1))
    n=enrolled_length(first)
    if n: return i,start+n
    for stem in ('randomised','randomized','recruited'):
        if first.startswith(stem): return i,start+len(stem)
    if first=='randomly':
        seconds=('assigned','allocated','divided','distributed')
    elif first in ('underwent','received'):
        seconds=('randomisation','randomization')
    else: return None
    return next(((i+1,len(x)) for x in seconds if nxt.startswith(x)),None)

def number_at_end(s,i):
    """The count that word i ends with: (position in word, value) or None.
    Rejects decimals, ratios, ranges, percentages and numbers over six digits."""
    w=word(s,i); j=len(w)
    while j and w[j-1].isdecimal(): j-=1
    if not 1<=len(w)-j<=6: return None
    if j and w[j-1] in '.,/=<>-': return None
    if word(s,i+1)=='' or word(s,i+1).startswith('%'): return None
    return j,int(w[j:])

def whole_number(s,i):
    """As number_at_end, but the whole word must be the number."""
    n=number_at_end(s,i)
    return n[1] if n and n[0]==0 else None

# ---------- the counting phrases ----------
# Each takes (sentence, word index, earliest character) and returns
# (start character, last word, end character, number) or None.
def noun_after(s,i,most):
    """First people-noun within `most` filler words: (word, length) or None."""
    for j in skip(s,i,most):
        n=noun_length(word(s,j))
        if n: return j,n

def people_were_enrolled(s,i,low_at):
    """'120 adults were randomised'"""
    num=number_at_end(s,i)
    if not num or num[0]<low_at: return None
    for j in skip(s,i+1,7):
        if not is_noun(word(s,j)): continue
        # first choice: '... were [then] enrolled', up to nine words further on
        for k in skip(s,j+1,9):
            if low(word(s,k)) in ('were','was','being'):
                a=None
                if low(word(s,k+1)) in ('subsequently','then','prospectively'): a=action(s,k+2)
                a=a or action(s,k+1)
                if a: return num[0],a[0],a[1],num[1]
        a=action(s,j+1)
        if a: return num[0],a[0],a[1],num[1]

def enrolled_people(s,i,low_at):
    """'randomised a total of 120 adults'"""
    w=word(s,i)
    for p in range(low_at,len(w)):
        if not starts_word(w,p): continue
        a=action(s,i,p)
        if not a or a[1]!=len(word(s,a[0])): continue
        k=a[0]+1
        if [low(word(s,k+x)) for x in range(3)]==['a','total','of']: k+=3
        value=whole_number(s,k)
        if value is None: continue
        found=noun_after(s,k+1,6)
        if found: return p,found[0],found[1],value

def keyword_then_number(keywords):
    """'total of 120 adults', 'included 120 adults'"""
    def find(s,i,low_at):
        w=word(s,i)
        p=len(w)-len(keywords[0])
        if p<low_at or low(w[p:])!=keywords[0] or not starts_word(w,p): return None
        k=i+len(keywords)
        if [low(word(s,i+x)) for x in range(1,len(keywords))]!=keywords[1:]: return None
        value=whole_number(s,k)
        if value is None: return None
        found=noun_after(s,k+1,6)
        if found: return p,found[0],found[1],value
    return find

def people_took_part(s,i,low_at):
    """'120 adults completed'"""
    num=number_at_end(s,i)
    if not num or num[0]<low_at: return None
    for j in skip(s,i+1,6):
        if not is_noun(word(s,j)): continue
        for k in skip(s,j+1,4):
            w=low(word(s,k))
            for x in ('included','participated','completed'):
                if w.startswith(x): return num[0],k,len(x),num[1]
            if w=='took' and low(word(s,k+1)).startswith('part'): return num[0],k+1,4,num[1]

def number_of_people(s,i,low_at):
    """'120 healthy adults' (but not '120 of the adults' or '120 based ...')"""
    num=number_at_end(s,i)
    if not num or num[0]<low_at: return None
    for j in range(i+1,i+6):
        n=noun_length(word(s,j))
        if n: return num[0],j,n,num[1]
        w=low(word(s,j))
        barred=any(w.startswith(x) and (len(w)==len(x) or not is_word_char(w[len(x)])) for x in ('of','based'))
        if barred or not is_filler(w): return None

def n_equals(s,i,low_at):
    """'n = 120', with or without the spaces"""
    w=word(s,i)
    for p in range(low_at,len(w)):
        if low(w[p])!='n' or not starts_word(w,p): continue
        k,rest=i,w[p+1:]
        if not rest: k,rest=k+1,word(s,k+1)
        if not rest.startswith('='): continue
        rest=rest[1:]
        if not rest: k,rest=k+1,word(s,k+1)
        d=0
        while d<len(rest) and rest[d].isdecimal(): d+=1
        if not 1<=d<=6 or (d<len(rest) and is_word_char(rest[d])): continue
        return p,k,len(word(s,k))-len(rest)+d,int(rest[:d])

# ---------- counts that belong to one treatment arm ----------
def assigned_then_count(clause,i):
    """From position i (just after 'assigned to'): is there ', 40' or 'and 40' within 40 characters?"""
    if low(clause[i:i+4])=='the ': i+=4
    for j in range(i,min(i+41,len(clause))):
        for joiner in (',','and'):
            if low(clause[j:j+len(joiner)])==joiner:
                rest=clause[j+len(joiner):].lstrip()
                if rest[:1].isdecimal() and (len(rest)==1 or not is_word_char(rest[1])): return True
        if clause[j]==',': return False
    return False

def belongs_to_one_arm(after):
    """Looks at the 110 characters following a count, e.g. '40 women in the placebo group'."""
    words=after.split()
    if len(words)>1 and low(words[0]) in ('in','to'):
        k=2 if len(words)>2 and low(words[1])=='the' else 1
        if low(words[k]).startswith('each'): return True
    clause=after.split('.')[0].split(';')[0]
    for p in range(min(61,len(clause))):
        if not is_word_char(clause[p]) or not starts_word(clause,p): continue
        e=p
        while e<len(clause) and is_word_char(clause[e]): e+=1
        w=low(clause[p:e])
        if w in ('group','arm','received'): return True
        rest=clause[e:].lstrip()
        if len(rest)==len(clause)-e: continue          # no space after this word
        if w=='were':
            if low(rest[:5])=='given' and not is_word_char(rest[5:6] or ' '): return True
        elif w in ('assigned','allocated','randomised','randomized') and low(rest[:3])=='to ':
            if assigned_then_count(rest,3): return True
    return False

# ---------- choosing the answer ----------
TIERS=[('enrolled or randomised',[people_were_enrolled,enrolled_people]),
 ('total or included',[keyword_then_number(['total','of']),people_took_part,keyword_then_number(['included'])]),
 ('only count of people',[number_of_people]),
 ('single n =',[n_equals])]

def matches(find,sents,t):
    """All non-overlapping matches, left to right: (number, quoted words, end position)."""
    for s in sents:
        i=low_at=0
        while i<len(s):
            m=find(s,i,low_at)
            if not m: i,low_at=i+1,0; continue
            start,last,used,value=m
            end=s[last][0]+used
            yield value,t[s[i][0]+start:end],end
            i,low_at=last,used

def read(text):
    t=clean(text); sents=sentences(t)
    for name,finders in TIERS:
        hits=[(value,quote) for find in finders for value,quote,end in matches(find,sents,t)
              if value>=5 and not ('people' in name and belongs_to_one_arm(t[end:end+110]))]
        nums=sorted({n for n,_ in hits})
        if len(nums)==1: return nums[0],name,hits[0][1]
        if len(nums)>1: return None,'more than one number: '+' / '.join(map(str,nums)),hits[0][1]
    return None,'no number found',''
