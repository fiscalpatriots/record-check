"""Reads the number of people enrolled or randomised from a trial abstract.
read(text) returns (number or None, reason, quoted words).

No regular expressions. The text is cleaned in plain steps, split into
sentences and words, and the words are walked with ordinary loops."""
import html

UNIT_WORDS = {w: i for i, w in enumerate(
    'one two three four five six seven eight nine ten eleven twelve thirteen '
    'fourteen fifteen sixteen seventeen eighteen nineteen'.split(), start=1)}
TENS_WORDS = {w: 10 * i for i, w in enumerate(
    'twenty thirty forty fifty sixty seventy eighty ninety'.split(), start=2)}
MONTHS = {'Jan', 'January', 'Feb', 'February', 'Mar', 'March', 'Apr', 'April', 'May',
          'Jun', 'June', 'Jul', 'July', 'Aug', 'August', 'Sep', 'Sept', 'September',
          'Oct', 'October', 'Nov', 'November', 'Dec', 'December'}
DATE_PREPOSITIONS = {'in', 'from', 'since', 'between', 'and', 'to', 'until'}
PEOPLE_AFTER_SPACED = {'patients', 'participants', 'subjects', 'adults', 'children',
                       'women', 'men', 'people', 'individuals'}
NOUNS = {'patients', 'patient', 'participants', 'participant', 'subjects', 'subject',
         'adults', 'adult', 'children', 'women', 'men', 'volunteers', 'volunteer',
         'individuals', 'individual', 'people', 'persons', 'person', 'infants', 'infant',
         'neonates', 'newborns', 'newborn', 'adolescents', 'adolescent', 'students',
         'student', 'cases', 'veterans', 'smokers', 'mothers', 'families', 'couples',
         'pairs', 'dyads', 'eyes', 'females', 'males', 'survivors', 'residents',
         'athletes', 'nurses', 'caregivers', 'parturients', 'girls', 'boys'}
ENROLLED_WORDS = {'enrolled', 'enroled'}
RANDOMISED_WORDS = {'randomised', 'randomized'}
RECRUITED_WORDS = {'recruited'}
ASSIGNED_WORDS = {'assigned', 'allocated', 'divided', 'distributed'}
RANDOMISATION_WORDS = {'randomisation', 'randomization'}
WERE_WORDS = {'were', 'was', 'being'}
ADVERB_WORDS = {'subsequently', 'then', 'prospectively'}
INCLUDED_WORDS = {'included', 'participated', 'completed'}
ARM_WORDS = {'group', 'arm', 'received'}
TAIL_PUNCT = '.,;:!?)]}"\''
LEAD_PUNCT = '([{"\''
EDGE_PUNCT = LEAD_PUNCT + TAIL_PUNCT
DIGITS = '0123456789'
GLUE_MARK = '\x01'  # marks a number written straight after '=' (as in n=120)


# ---- small word helpers -------------------------------------------------

def norm(word):
    """Lower-case word with brackets, quotes and punctuation removed from both ends."""
    return word.replace(GLUE_MARK, '').strip(EDGE_PUNCT).lower()


def bare(word):
    """Lower-case word that is not followed by punctuation (the old patterns needed a space after it).
    Returns '' when the word ends in punctuation."""
    w = word.replace(GLUE_MARK, '').lstrip(LEAD_PUNCT).lower()
    return '' if w[-1:] in TAIL_PUNCT else w


def split_tail(word):
    """Split a word into its core and any trailing punctuation."""
    core = word.rstrip(TAIL_PUNCT)
    return core, word[len(core):]


def is_number_word(word):
    return word in UNIT_WORDS or word in TENS_WORDS or word in ('hundred', 'thousand')


def number_words_value(words):
    total = current = 0
    for w in words:
        if w in UNIT_WORDS:
            current += UNIT_WORDS[w]
        elif w in TENS_WORDS:
            current += TENS_WORDS[w]
        elif w == 'hundred':
            current = (current or 1) * 100
        elif w == 'thousand':
            total += (current or 1) * 1000
            current = 0
    return total + current


def is_year(word):
    core, _ = split_tail(word)
    return len(core) == 4 and core.isdigit() and core[:2] in ('19', '20')


# ---- cleaning, word by word ---------------------------------------------

def strip_tags(s):
    while True:
        start = s.find('<')
        if start < 0:
            return s
        end = s.find('>', start + 1)
        if end < 0:
            return s
        s = s[:start] + ' ' + s[end + 1:]


def fold_number_words(words):
    """Turn runs such as 'two hundred and forty' or 'fifty-six' into digits (values of 10 or more only)."""
    out = []
    i = 0
    while i < len(words):
        j = i
        run = []
        tail = ''
        while j < len(words):
            core, t = split_tail(words[j])
            parts = core.lower().split('-')
            if core and all(is_number_word(p) for p in parts):
                run.extend(parts)
                j += 1
                if t:
                    tail = t
                    break
            elif core.lower() == 'and' and run and not t and j + 1 < len(words) \
                    and all(is_number_word(p) for p in split_tail(words[j + 1])[0].lower().split('-')):
                j += 1
            else:
                break
        if run and number_words_value(run) >= 10:
            out.append(str(number_words_value(run)) + tail)
            i = j
        else:
            out.append(words[i])
            i += 1
    return out


def join_thousand_commas(words):
    out = []
    for w in words:
        core, tail = split_tail(w)
        parts = core.split(',')
        if len(parts) > 1 and 1 <= len(parts[0]) <= 3 and parts[0].isdigit() \
                and all(len(p) == 3 and p.isdigit() for p in parts[1:]):
            out.append(''.join(parts) + tail)
        else:
            out.append(w)
    return out


def join_spaced_thousands(words):
    out = []
    i = 0
    while i < len(words):
        if i + 2 < len(words) and words[i].isdigit() and len(words[i]) <= 3 \
                and words[i + 1].isdigit() and len(words[i + 1]) == 3 \
                and norm(words[i + 2]) in PEOPLE_AFTER_SPACED:
            out.append(words[i] + words[i + 1])
            i += 2
        else:
            out.append(words[i])
            i += 1
    return out


def fold_dates(words):
    """Replace 'June 5, 2019', 'June 2019' and 'in 2019' by the word DATE."""
    out = []
    i = 0
    while i < len(words):
        core, _ = split_tail(words[i])
        if core.rstrip('.') in MONTHS:
            j = i + 1
            if j < len(words) and words[j].rstrip(',').isdigit() and len(words[j].rstrip(',')) <= 2:
                j += 1
            if j < len(words) and is_year(words[j]):
                out.append('DATE' + split_tail(words[j])[1])
                i = j + 1
                continue
        if words[i].lower() in DATE_PREPOSITIONS and i + 1 < len(words) and is_year(words[i + 1]):
            out.append('DATE' + split_tail(words[i + 1])[1])
            i += 2
            continue
        out.append(words[i])
        i += 1
    return out


def clean_words(text):
    s = html.unescape(text)
    s = strip_tags(s)
    for ch in '\u2009\u202f\u00a0\u2002\u2003':
        s = s.replace(ch, ' ')
    s = s.replace('\u00b7', '.').replace('\u2011', '-')
    # '=' is split off as its own word; a number written straight after it is marked
    spaced = []
    for k, ch in enumerate(s):
        if ch == '=':
            glued = k + 1 < len(s) and s[k + 1] in DIGITS
            spaced.append(' = ' + (GLUE_MARK if glued else ''))
        else:
            spaced.append(ch)
    words = ''.join(spaced).split()
    words = fold_number_words(words)
    words = join_thousand_commas(words)
    words = join_spaced_thousands(words)
    return fold_dates(words)


def sentences_of(text):
    """Split the cleaned words into sentences. A word ending in . ! ? or ; closes a sentence."""
    sentences, current = [], []
    for w in clean_words(text):
        if w[-1:] in ('.', '!', '?', ';'):
            core = w.rstrip('.!?;')
            if core:
                current.append(core)
            sentences.append(current)
            current = []
        else:
            current.append(w)
    if current:
        sentences.append(current)
    return [s for s in sentences if s]


# ---- matching helpers --------------------------------------------------

def is_filler(words, k):
    """A filler word may be any word without a full stop, semicolon or colon inside it."""
    return not any(c in words[k] for c in '.;:')


def is_plain_filler(words, k):
    return is_filler(words, k) and norm(words[k]) not in ('of', 'based')


def candidates(words, start, max_fill, pred, filler=is_filler):
    """Positions p (at most max_fill filler words after start) where pred(p) holds, nearest first."""
    found = []
    for p in range(start, min(len(words), start + max_fill + 1)):
        if pred(p):
            found.append(p)
        if not filler(words, p):
            break
    return found


def word_in(words, k, options, strict):
    """Strict: the word must not be followed by punctuation. Lenient: punctuation is ignored."""
    if k >= len(words):
        return False
    return (bare(words[k]) if strict else norm(words[k])) in options


def is_noun(words, k, strict=True):
    return word_in(words, k, NOUNS, strict)


def act_length(words, k, strict=True):
    """Words an enrolment or randomisation phrase takes at k (0 if none).
    The last word is only checked strictly when the old pattern needed a space after it."""
    if k >= len(words):
        return 0
    if word_in(words, k, ENROLLED_WORDS | RANDOMISED_WORDS | RECRUITED_WORDS, strict):
        return 1
    if k + 1 < len(words):
        w = bare(words[k])
        if w == 'randomly' and word_in(words, k + 1, ASSIGNED_WORDS, strict):
            return 2
        if w in ('underwent', 'received') and word_in(words, k + 1, RANDOMISATION_WORDS, strict):
            return 2
    return 0


def plain_digits(words, k, strict=True):
    if k >= len(words):
        return None
    core = bare(words[k]) if strict else norm(words[k])
    if 1 <= len(core) <= 6 and all(c in DIGITS for c in core):
        return int(core)
    return None


def count_at(words, k):
    """A plain count: 1 to 6 digits, followed by a space, not a percentage and not glued to '='."""
    if k < len(words) and words[k].startswith(GLUE_MARK):
        return None
    n = plain_digits(words, k, strict=True)
    if n is None or (k + 1 < len(words) and words[k + 1].startswith('%')):
        return None
    return n


def were_act_end(words, p):
    """If words[p] is were/was/being followed by an enrolment phrase, return the phrase's last index."""
    if not word_in(words, p, WERE_WORDS, strict=True):
        return None
    options = [p + 1]
    if p + 1 < len(words) and word_in(words, p + 1, ADVERB_WORDS, strict=True):
        options.insert(0, p + 2)
    for r in options:
        length = act_length(words, r, strict=False)
        if length:
            return r + length - 1
    return None


def after_noun_end(words, q):
    """The text after a count and noun: '... were ... enrolled', or 'enrolled' straight away."""
    for p in candidates(words, q + 1, 9, lambda p: were_act_end(words, p) is not None):
        return were_act_end(words, p)
    length = act_length(words, q + 1, strict=False)
    return q + length if length else None


def arm_like(words, p):
    """True when the words after a count say the count belongs to one treatment arm."""
    tail = words[p:]
    if tail and norm(tail[0]) in ('in', 'to'):
        rest = [norm(t) for t in tail[1:3]]
        if rest[:1] == ['each'] or rest[:2] == ['the', 'each']:
            return True
    window, length = [], 0
    for t in tail:
        if length > 60:
            break
        window.append(norm(t))
        length += len(t) + 1
    if any(w in ARM_WORDS for w in window):
        return True
    for k in range(len(window) - 1):
        if window[k] == 'were' and window[k + 1] == 'given':
            return True
        if window[k] in ASSIGNED_WORDS | RANDOMISED_WORDS | {'allocated'} and window[k + 1] == 'to':
            for j in range(k + 2, min(len(tail) - 1, k + 10)):
                if (tail[j].endswith(',') or norm(tail[j]) == 'and') and norm(tail[j + 1]).isdigit():
                    return True
    return False


# ---- the matchers: each takes (words, i) and returns (count, last index) or None

def match_enrolled_a(words, i):
    """'120 patients were enrolled' and '120 patients enrolled'."""
    count = count_at(words, i)
    if count is None:
        return None
    for q in candidates(words, i + 1, 7, lambda k: is_noun(words, k, strict=True)):
        end = after_noun_end(words, q)
        if end is not None:
            return count, end
    return None


def match_enrolled_b(words, i):
    """'enrolled a total of 120 patients'."""
    length = act_length(words, i, strict=True)
    if not length:
        return None
    p = i + length
    starts = [p]
    if [bare(w) for w in words[p:p + 3]] == ['a', 'total', 'of']:
        starts.insert(0, p + 3)
    for start in starts:
        count = count_at(words, start)
        if count is None:
            continue
        for q in candidates(words, start + 1, 6, lambda k: is_noun(words, k, strict=False)):
            return count, q
    return None


def match_total_of(words, i):
    """'total of 120 patients'."""
    if not word_in(words, i, {'total'}, True) or not word_in(words, i + 1, {'of'}, True):
        return None
    count = count_at(words, i + 2)
    if count is None:
        return None
    for q in candidates(words, i + 3, 6, lambda k: is_noun(words, k, strict=False)):
        return count, q
    return None


def match_count_included(words, i):
    """'120 patients ... included' (or participated, completed, took part) within four words."""
    count = count_at(words, i)
    if count is None:
        return None

    def keyword(p):
        if word_in(words, p, INCLUDED_WORDS, strict=False):
            return True
        return word_in(words, p, {'took'}, True) and word_in(words, p + 1, {'part'}, False)

    for q in candidates(words, i + 1, 6, lambda k: is_noun(words, k, strict=True)):
        for r in candidates(words, q + 1, 4, keyword):
            return count, (r + 1 if bare(words[r]) == 'took' else r)
    return None


def match_included_count(words, i):
    """'included 120 patients'."""
    if not word_in(words, i, {'included'}, True):
        return None
    count = count_at(words, i + 1)
    if count is None:
        return None
    for q in candidates(words, i + 2, 6, lambda k: is_noun(words, k, strict=False)):
        return count, q
    return None


def match_only_count(words, i):
    """A bare count followed by a people noun; skipped when the count names one treatment arm."""
    count = count_at(words, i)
    if count is None:
        return None
    found = candidates(words, i + 1, 4, lambda k: is_noun(words, k, strict=False), is_plain_filler)
    if not found:
        return None
    q = found[0]
    if arm_like(words, q + 1):
        return None
    return count, q


def match_single_n(words, i):
    """'n = 120' (the '=' is split off during cleaning)."""
    if not word_in(words, i, {'n'}, True) or i + 2 >= len(words) or words[i + 1] != '=':
        return None
    count = plain_digits(words, i + 2, strict=False)
    if count is None:
        return None
    return count, i + 2


# ---- scanning and tiers -------------------------------------------------

def quote_of(words):
    cleaned = [w.replace(GLUE_MARK, '') for w in words]
    cleaned[0] = cleaned[0].lstrip(LEAD_PUNCT)
    cleaned[-1] = cleaned[-1].rstrip(TAIL_PUNCT)
    return ' '.join(cleaned)


def scan(sentences, matcher):
    """Run one matcher left to right over every sentence; matches do not overlap."""
    hits = []
    for words in sentences:
        i = 0
        while i < len(words):
            found = matcher(words, i)
            if found is None:
                i += 1
                continue
            count, end = found
            hits.append((count, quote_of(words[i:end + 1])))
            i = end + 1
    return hits


TIERS = [
    ('enrolled or randomised', [match_enrolled_a, match_enrolled_b]),
    ('total or included', [match_total_of, match_count_included, match_included_count]),
    ('only count of people', [match_only_count]),
    ('single n =', [match_single_n]),
]


def read(text):
    sentences = sentences_of(text)
    for name, matchers in TIERS:
        hits = []
        for matcher in matchers:
            hits.extend(scan(sentences, matcher))
        hits = [h for h in hits if h[0] >= 5]
        nums = sorted({n for n, _ in hits})
        if len(nums) == 1:
            return nums[0], name, hits[0][1]
        if len(nums) > 1:
            return None, 'more than one number: ' + ' / '.join(map(str, nums)), hits[0][1]
    return None, 'no number found', ''
