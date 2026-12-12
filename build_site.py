import argparse
import collections
from select_examples import select_examples
import gzip
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT.parent / 'tdo_unified'
OUT = ROOT / 'docs/data'



def write(name, data):
    raw=json.dumps(data, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    (OUT / name).write_bytes(raw)
    (OUT / (name + '.gz')).write_bytes(gzip.compress(raw, mtime=0))


def build(database=None):
    OUT.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(database or DATA / 'corpus.sqlite')
    entries = {}
    for (raw,) in db.execute('SELECT data FROM lexicon ORDER BY source_id'):
        item = json.loads(raw)
        form = item['form']
        entry = entries.setdefault(form, {'id': 'U+' + format(ord(form), 'X'), 'form': form, 'lf': '', 'reading': '', 'pos': '', 'en': [], 'zh': [], 'ja': [], 'sources': []})
        rec = item['raw']
        if item['source_id'] == 'gx_dictionary':
            entry.update(lf=item['li_fanwen_number'], reading=rec.get('Phonetics', ''), pos=rec.get('Part of Speech', ''))
            if rec.get('Meaning'):
                entry['en'].append(rec['Meaning'])
            entry['sources'].append({'name': 'MiCA · GX202411', 'url': 'https://github.com/wjhuah/MiCA/blob/main/dictionary/dictionary_GX202411.json'})
        else:
            for lang in ['en', 'zh', 'ja']:
                vals = rec.get('definitions', {}).get(lang, [])
                if isinstance(vals, str):
                    vals = [vals]
                entry[lang].extend(x for x in vals if isinstance(x, str) and x.strip())
            for name, source in rec.get('sources', {}).items():
                if isinstance(source, dict) and source.get('exists') and str(source.get('url', '')).startswith(('https://', 'http://')):
                    entry['sources'].append({'name': name, 'url': source['url']})
    documents = {r[0]: json.loads(r[1]) for r in db.execute('SELECT id,data FROM documents')}
    translations = collections.defaultdict(list)
    for uid, lang, kind, text in db.execute('SELECT unit_id,language,kind,text FROM translations'):
        if kind != 'interlinear_gloss':
            translations[uid].append({'lang': lang, 'kind': kind, 'text': text})
    annotations = collections.defaultdict(list)
    for uid, raw in db.execute('SELECT unit_id,data FROM tokens'):
        annotations[uid].append(json.loads(raw))
    grouped = {}
    for (raw,) in db.execute('SELECT data FROM units'):
        row = json.loads(raw)
        tr = translations[row['id']]
        priority = (bool(row['quality_flags']), not bool(tr), row['unit_type'] != 'annotated_sentence', abs(row['tangut_character_count'] - 20), row['id'])
        group = row['text_group_id']
        if group not in grouped or priority < grouped[group][0]:
            grouped[group] = (priority, row)
    prepared = {}
    for group, (_, row) in grouped.items():
        prepared[group] = {'key': group, 'text': row['text'], 'length': row['tangut_character_count'],
                           'translations': translations[row['id']], 'document_id': row['document_id'],
                           'work': documents[row['document_id']]['title'], 'type': row['unit_type'],
                           'flags': row['quality_flags'], 'tokens': annotations[row['id']]}
    per_char = collections.defaultdict(list)
    for group, (priority, row) in grouped.items():
        for c in set(row['tangut_key']):
            if c in entries:
                per_char[c].append((priority, group))
    selected = set()
    for form, entry in entries.items():
        for lang in ['en', 'zh', 'ja']:
            entry[lang] = list(dict.fromkeys(entry[lang]))
        hits = sorted(per_char[form])
        entry['count'] = len(hits)
        entry['examples'] = [c['key'] for c in select_examples(entry, [prepared[g] for _, g in hits], n=3)]
        selected.update(entry['examples'])
    shards = collections.defaultdict(dict)
    for group in sorted(selected):
        row = grouped[group][1]
        doc = documents[row['document_id']]
        loc = row['locator']
        location = loc.get('position') or loc.get('sent_id') or ('line ' + str(loc['line']) if 'line' in loc else '')
        record = {'id': row['id'], 'text': row['text'], 'translations': translations[row['id']], 'work': doc['title'],
                  'location': location, 'type': row['unit_type'], 'source': row['source_id'], 'flags': row['quality_flags']}
        if row['source_id'] == 'mica_ud':
            record['url'] = 'https://github.com/wjhuah/MiCA/blob/main/treebank/txg_mica-ud-test.conllu'
        elif row['source_id'] == 'lcdtt':
            record['source_file'] = loc['zip_member'].split('/')[-1]
        bucket = int(group[-2:], 16) % 32
        shards[f'{bucket:02x}'][group] = record
    for bucket, content in shards.items():
        write('examples-' + bucket + '.json', content)
    catalog = sorted(entries.values(), key=lambda e: ord(e['form']))
    write('dictionary.json', catalog)
    write('stats.json', {'entries': len(catalog), 'corpus_units': db.execute('SELECT COUNT(*) FROM units').fetchone()[0],
                         'text_groups': len(grouped), 'entries_with_matches': sum(e['count'] > 0 for e in catalog),
                         'displayed_example_records': len(selected)})
    print(json.dumps({'entries': len(catalog), 'example_records': len(selected), 'shards': len(shards), 'data_MB': round(sum(p.stat().st_size for p in OUT.glob('*.json')) / 1e6, 2)}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--database', type=Path)
    parser.add_argument('--output', type=Path, default=ROOT / 'docs/data')
    args = parser.parse_args()
    OUT = args.output
    build(args.database)
