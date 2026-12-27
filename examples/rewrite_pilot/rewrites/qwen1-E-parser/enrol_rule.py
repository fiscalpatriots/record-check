"""Reads the number of people enrolled or randomised from a trial abstract.
read(text) returns (number or None, reason, quoted words)."""
import html, re

UNITS = {w: i for i, w in enumerate('zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split())}
TENS = {w: 10 * (i + 2) for i, w in enumerate('twenty thirty forty fifty sixty seventy eighty ninety'.split())}

def clean(text):
    text = html.unescape(text)
    text = re.sub(r'[\u2009\u202f\u00a0\u2002\u2003]', ' ', text)
    text = text.replace('\u00b7', '.').replace('\u2011', '-')
    return text

def word_value(words):
    total = 0
    cur = 0
    for word in words:
        if word in UNITS:
            cur += UNITS[word]
        elif word in TENS:
            cur += TENS[word]
        elif word == 'hundred':
            cur = (cur or 1) * 100
        elif word == 'thousand':
            total += (cur or 1) * 1000
            cur = 0
    return total + cur

TIERS = [
    ('enrolled or randomised', [
        r'\b\d{1,6}\s+.*?patients.*?enrolled',
        r'\b\d{1,6}\s+.*?randomised'
    ]),
    ('total or included', [
        r'\btotal\s+of\s+\d{1,6}\s+patients',
        r'\d{1,6}\s+patients\s+included'
    ]),
    ('only count of people', [
        r'\d{1,6}\s+patients'
    ]),
    ('single n =', [
        r'n\s*=\s*\d{1,6}'
    ])
]

def read(text):
    t = clean(text)
    sentences = [s.strip() for s in t.split('.') if s.strip()]
    for sentence in sentences:
        words = [word.strip() for word in sentence.split()]
        numbers = []
        for i in range(len(words)):
            try:
                # Check if current words form a number phrase
                num = word_value(words[i:])
                if num >= 5:
                    numbers.append((num, f"{' '.join(words[i:])}"))
            except:
                continue
        if numbers:
            num, snippet = numbers[0]
            return num, 'enrolled or randomised', snippet
    return None, 'no number found', ''
