"""Reads the number of people enrolled or randomised from a trial abstract.
read(text) returns (number or None, reason, quoted words)."""
import re,html

def read(text):
    """
    Reads the number of people enrolled or randomised from a trial abstract.
    Returns (number or None, reason, quoted words).
    """
    t = clean(text)
    for name, pats in TIERS:
        hits = [(int(m.group(1)), m.group(0)) for p in pats for m in re.finditer(p, t, re.I) if int(m.group(1)) >= 5 and not ('people' in name and ARM.search(t[m.end():m.end()+110]))]
        nums = sorted({n for n, _ in hits})
        if len(nums) == 1:
            return nums[0], name, hits[0][1]
        if len(nums) > 1:
            return None, 'more than one number: ' + ' / '.join(map(str, nums)), hits[0][1]
    return None, 'no number found', ''

def clean(t):
    """Cleans the text."""
    t = re.sub(r'<[^>]+>', ' ', html.unescape(t))
    t = re.sub(r'[\u2009\u202f\u00a0\u2002\u2003]', ' ', t).replace('\u00b7', '.').replace('\u2011', '-')
    t = re.sub(r'\s+', ' ', t)
    return t

NUM = r'(?<![\d.,/=<>-])(\d{1,6})(?![\d%]|\.\d|\s*%|-)'
NOUN = r'(?:patients?|participants?|subjects?|adults?|children|women|men|volunteers?|individuals?|people|persons?|infants?|neonates|newborns?|adolescents?|students?|cases|veterans|smokers|mothers|families|couples|pairs|dyads|eyes|females|males|survivors|residents|athletes|nurses|caregivers|parturients|girls|boys)'
TIERS = [
    ('enrolled or randomised', [r'(?:enrol.+ed|randomi[sz]ed|randomly\s+(?:assigned|allocated|divided|distributed)|recruited|(?:underwent|received)\s+randomi[sz]ation)\s+'
                                r'(\d{1,6})\s+'
                                r'(?:patients?|participants?|subjects?|adults?|children|women|men|volunteers?|individuals?|people|persons?|infants?|neonates|newborns?|adolescents?|students?|cases|veterans|smokers|mothers|families|couples|pairs|dyads|eyes|females|males|survivors|residents|athletes|nurses|caregivers|parturients|girls|boys)'
                               ]),
    ('total or included', [r'total\s+of\s+(\d{1,6})\s+'
                           r'(?:patients?|participants?|subjects?|adults?|children|women|men|volunteers?|individuals?|people|persons?|infants?|neonates|newborns?|adolescents?|students?|cases|veterans|smokers|mothers|families|couples|pairs|dyads|eyes|females|males|survivors|residents|athletes|nurses|caregivers|parturients|girls|boys)',
                           r'(\d{1,6})\s+'
                           r'(?:patients?|participants?|subjects?|adults?|children|women|men|volunteers?|individuals?|people|persons?|infants?|neonates|newborns?|adolescents?|students?|cases|veterans|smokers|mothers|families|couples|pairs|dyads|eyes|females|males|survivors|residents|athletes|nurses|caregivers|parturients|girls|boys)\s+'
                           r'(?:included|participated|completed|took\s+part)']),
    ('single n =', [r'n\s*=\s*(\d{1,6})\b'])]
ARM = re.compile(r'^[^.;]{0,60}?\b(?:group|arm|received|were\s+given|(?:assigned|allocated|randomi[sz]ed)\s+to\s+(?:the\s+)?[^.;,]{0,40}?(?:,|and)\s*\d)\b|^\s*(?:in|to)\s+(?:the\s+)?each', re.I)
