"""Reads enrolled count."""

import re

def clean(t):
    t = re.sub(r'<[^>]+>', ' ', t)
    t = re.sub(r'[\u2009\u202f\u00a0\u2002\u2003]', ' ', t)
    t = t.replace('\u00b7', '.').replace('\u2011', '-')
    t = re.sub(r'\b(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)\b', lambda m: str(int(m.group(0))), t)
    t = re.sub(r'(?<=\d),(?=\d{3}\b)', '', t)
    t = re.sub(r'\b(\d{1,3})\s+(\d{3})\b', r'\1\2', t)
    t = re.sub(r'\b(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember))\.\s+\d{1,2},?\s+\d{4}\b', 'DATE', t)
    t = re.sub(r'\b(?:in|from|since|between|and|to|until)\s+\d{4}\b', 'DATE', t)
    return re.sub(r'\s+', ' ', t)

def read(text):
    t = clean(text)
    for name, patterns in [('enrolled or randomised', [r'\b(\d+)\s+.*?patients?\b']),
                           ('total or included', [r'\btotal\s+of\s+(\d+)\s+patients?\b']),
                           ('only count of people', [r'(\d+)\s+people\b']),
                           ('single n =', [r'n\s*=\s*(\d+)'])]:
        for pattern in patterns:
            match = re.search(pattern, t)
            if match:
                try:
                    number = int(match.group(1))
                except ValueError:
                    continue
                return number, name, match.group()
    return None, 'no number found', ''
