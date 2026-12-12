import re
import unicodedata

STOP_WORDS = set('a an the of to in on for with and or is are be as by at from it this that who which one used indicates'.split())
ZH_MAP = str.maketrans({'網':'网','羅':'罗','詞':'词','書':'书','鳥':'鸟','獸':'兽','魚':'鱼','種':'种','見':'见','說':'说','語':'语','學':'学','國':'国','體':'体','愛':'爱','樂':'乐','馬':'马','門':'门','來':'来','時':'时','長':'长','聲':'声','發':'发','頭':'头','親':'亲','與':'与','為':'为','風':'风','雲':'云','龍':'龙'})
POS = {'N':'NOUN','V':'VERB','A':'ADJ','ADJ':'ADJ','ADV':'ADV','PRON':'PRON','NUM':'NUM','PREP':'ADP','POSTP':'ADP','PART':'PART','CONJ':'CCONJ'}
LEXICOGRAPHIC_WORKS = {'同音','同义','同義','文海宝韵','文海寶韻','五音切韵','五音切韻'}


def normalized(text):
    return ''.join(unicodedata.normalize('NFC', text).split()).casefold()


def english_words(text):
    words = set(re.findall('[a-z]+', text.lower())) - STOP_WORDS
    return words | {w[:-1] for w in words if len(w) > 4 and w.endswith('s')}


def chinese_terms(values):
    text = re.sub(r'(?:名詞|動詞|形容詞|副詞|助詞|介詞|代詞|量詞|连词|名词|动词|形容词|副词|助词|介词|代词|量词)', '', '；'.join(values))
    return {w.translate(ZH_MAP) for w in re.findall(r'[\u3400-\u9fff]+', text)}


def prepare_entry(entry):
    return {'en': english_words(' '.join(entry['en'])), 'zh': chinese_terms(entry['zh']),
            'pos': POS.get(entry.get('pos', '')), 'form': entry['form']}


def primary_translations(candidate):
    return [t for t in candidate['translations'] if t['kind'] != 'interlinear_gloss' and t['text'].strip() not in {'', '...', '…'}]


def eligible(candidate, target):
    if target['form'] not in candidate['text'] or candidate['length'] < 6:
        return False
    if candidate['type'] == 'transcription_line' or candidate.get('flags'):
        return False
    translations = primary_translations(candidate)
    if not translations:
        return False
    meaningful = False
    for tr in translations:
        if tr['lang'] == 'en' and len(re.findall('[A-Za-z]+', tr['text'])) >= 4:
            meaningful = True
        if tr['lang'] == 'zh' and len(re.findall(r'[\u3400-\u9fff]', tr['text'])) >= 6:
            pieces = re.split('[、·]', tr['text'])
            if not (len(pieces) >= 4 and all(len(p.strip()) <= 5 for p in pieces)):
                meaningful = True
    if not meaningful:
        return False
    matches = [t for t in candidate.get('tokens', []) if t['form'] == target['form'] or t['lemma'] == target['form']]
    if matches and target['pos'] and all(t['upos'] != target['pos'] for t in matches):
        return False
    return True


def score(candidate, target, selected=()):
    value = 2.0
    tokens = [t for t in candidate.get('tokens', []) if t['form'] == target['form'] or t['lemma'] == target['form']]
    if tokens:
        value += 1.0
        if any(t['lemma'] == target['form'] and t['form'] == target['form'] for t in tokens):
            value += 0.2
    overlap = any(target['en'] & english_words(tr['text']) for tr in candidate['translations'] if tr['lang'] == 'en')
    overlap = overlap or any(term in tr['text'].translate(ZH_MAP) for tr in candidate['translations'] if tr['lang'] == 'zh' for term in target['zh'])
    if overlap:
        value += 3.0
    length = candidate['length']
    if length < 10:
        value -= 0.5
    if length > 30:
        value -= 0.04 * (length - 30)
    if candidate['work'] in LEXICOGRAPHIC_WORKS:
        value -= 0.5
    if any(p['document_id'] == candidate['document_id'] for p in selected):
        value -= 1.5
    return value


def translation_key(candidate):
    trs = primary_translations(candidate)
    preferred = sorted(trs, key=lambda t: ({'en': 0, 'zh': 1, 'ja': 2}.get(t['lang'], 3), t['kind']))
    return normalized(preferred[0]['text']) if preferred else ''


def select_examples(entry, candidates, n=3):
    target = prepare_entry(entry)
    pool = [c for c in candidates if eligible(c, target)]
    base = {c['key']: score(c, target) for c in pool}
    selected, texts, translations = [], set(), set()
    while pool and len(selected) < n:
        best = max(pool, key=lambda c: (base[c['key']] - (1.5 if any(p['document_id'] == c['document_id'] for p in selected) else 0), -c['length'], c['key']))
        pool.remove(best)
        text, translation = normalized(best['text']), translation_key(best)
        if text in texts or translation in translations:
            continue
        selected.append(best)
        texts.add(text)
        translations.add(translation)
    return selected
