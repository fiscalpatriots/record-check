"""Reads the number of people enrolled or randomised from a trial abstract.
read(text) returns (number or None, reason, quoted words)."""
import re
import html

# Number word constants for parsing
UNITS = {w: i for i, w in enumerate('zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split())}
TENS = {w: 10 * (i + 2) for i, w in enumerate('twenty thirty forty fifty sixty seventy eighty ninety'.split())}

# Regex pattern for word number parsing
WORDNUM = re.compile(r'\b(?:' + '|'.join(list(UNITS.keys())[1:] + list(TENS.keys()) + ['hundred', 'thousand']) + r')\b', re.IGNORECASE)

def word_value(s):
    """Converts English number words to integer value (e.g., 'two hundred' -> 200)."""
    total = cur = 0
    for word in re.findall(r'[a-z]+', s.lower()):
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

def clean(text):
    """Clean and normalize text for number extraction."""
    # Remove HTML tags and escape special characters
    text = re.sub(r'<[^>]+>', ' ', html.unescape(text))
    
    # Standardize whitespace and punctuation
    text = re.sub(r'[\u2009\u202f\u00a0\u2002\u2003]', ' ', text)
    text = text.replace('\u00b7', '.').replace('\u2011', '-')
    
    # Convert number words to digits (only when value >= 10)
    def convert_to_digit(match):
        num = word_value(match.group())
        return str(num) if num >= 10 else match.group()
    text = WORDNUM.sub(convert_to_digit, text)
    
    # Remove thousand separators
    text = re.sub(r'(?<=\d),(?=\d{3}\b)', '', text)
    
    # Standardize number-word patterns
    text = re.sub(r'\b(\d{1,3})\s+(\d{3})(?=\s+(?:patients|participants|subjects|adults|children|women|men|people|individuals))', r'\1\2', text)
    
    # Replace date patterns
    MONTH_PATTERN = r'(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)'
    text = re.sub(r'\b' + MONTH_PATTERN + r'\.?\s+(?:\d{1,2},?\s+)?(?:19|20)\d\d\b', 'DATE', text)
    text = re.sub(r'\b(?:in|from|since|between|and|to|until)\s+(?:19|20)\d\d\b', 'DATE', text, flags=re.IGNORECASE)
    
    # Normalize whitespace
    return re.sub(r'\s+', ' ', text)

# Pattern definitions for number extraction
NOUN_PATTERN = r'(?:patients?|participants?|subjects?|adults?|children|women|men|volunteers?|individuals?|people|persons?|infants?|neonates|newborns?|adolescents?|students?|cases|veterans|smokers|mothers|families|couples|pairs|dyads|eyes|females|males|survivors|residents|athletes|nurses|caregivers|parturients|girls|boys)'
FILL_PATTERN = r'(?:[^\s.;:]+)\s+'
ACT_PATTERN = r'(?:enrol+ed|randomi[sz]ed|randomly\s+(?:assigned|allocated|divided|distributed)|recruited|(?:underwent|received)\s+randomi[sz]ation)'
ARM_PATTERN = r'^[^.;]{0,60}?\b(?:group|arm|received|were\s+given|(?:assigned|allocated|randomi[sz]ed)\s+to\s+(?:the\s+)?[^.;,]{0,40}?(?:,|and)\s*\d)\b|^\s*(?:in|to)\s+(?:the\s+)?each'

# Tier definitions for number extraction
TIERS = [
    (
        'enrolled or randomised',
        [
            r'\d{1,6}\s+' + FILL_PATTERN * 7 + NOUN_PATTERN + r'\s+(?:' + FILL_PATTERN * 9 + r'(?:were|was|being)\s+(?:subsequently\s+|then\s+|prospectively\s+)?)?' + ACT_PATTERN,
            r'\b' + ACT_PATTERN + r'\s+(?:a\s+total\s+of\s+)?\d{1,6}\s+' + FILL_PATTERN * 6 + NOUN_PATTERN
        ]
    ),
    (
        'total or included',
        [
            r'\btotal\s+of\s+\d{1,6}\s+' + FILL_PATTERN * 6 + NOUN_PATTERN,
            r'\d{1,6}\s+' + FILL_PATTERN * 6 + NOUN_PATTERN + r'\s+' + FILL_PATTERN * 4 + r'(?:included|participated|completed|took\s+part)',
            r'included\s+\d{1,6}\s+' + FILL_PATTERN * 6 + NOUN_PATTERN
        ]
    ),
    (
        'only count of people',
        [
            r'\d{1,6}\s+(?:(?!of\b|based\b)[^\s.;:]+\s+){0,4}' + NOUN_PATTERN
        ]
    ),
    (
        'single n =',
        [
            r'n\s*=\s*(\d{1,6})'
        ]
    )
]

def read(text):
    """Extracts the number of people enrolled or randomised from text.
    
    Args:
        text: Input text string
    
    Returns:
        tuple: (number or None, reason, quoted words)
    """
    cleaned = clean(text)
    for tier_name, patterns in TIERS:
        matches = []
        for pattern in patterns:
            # Find all matches in text (case-insensitive)
            for match in re.finditer(pattern, cleaned, flags=re.IGNORECASE):
                # Skip matches that are too small or in treatment arm contexts
                try:
                    if not (int(match.group(1)) >= 5 and 'people' not in tier_name and ARM_PATTERN.search(cleaned[match.end():match.end()+110])):
                        matches.append((int(match.group(1)), match.group(0)))
                except (IndexError, AttributeError):
                    continue
        
        # Process matches for this tier
        numbers = {n for n, _ in matches}
        if len(numbers) == 1:
            return next(iter(numbers)), tier_name, next(iter(matches))[1]
        if len(numbers) > 1:
            return None, f'more than one number: {"/ ".join(map(str, sorted(numbers)))}', matches[0][1]
    
    return None, 'no number found', ''
