import gzip
import json
import unittest
from pathlib import Path

from select_examples import eligible, prepare_entry, select_examples

ROOT = Path(__file__).resolve().parent


def candidate(key, text, translation, document='a', upos=None):
    return {'key': key, 'text': text, 'length': len(text), 'document_id': document, 'work': document,
            'type': 'annotated_sentence', 'flags': [],
            'tokens': [{'form': '𗺞', 'lemma': '𗺞', 'upos': upos}] if upos else [],
            'translations': [{'lang': 'en', 'kind': 'translation', 'text': translation}]}


class SelectionTests(unittest.TestCase):
    def setUp(self):
        self.entry = {'form': '𗺞', 'en': ['net'], 'zh': ['網'], 'pos': 'N'}

    def test_matching_sense_and_pos(self):
        good = candidate('good', '𗺞𗗙𘝞𗗚𗼑𘞗', 'The net was spread over the water.', upos='NOUN')
        bad = candidate('bad', '𗺞𗗙𘝞𗗚𘞗𗼑', 'The man went home yesterday.')
        wrong = candidate('wrong', '𗺞𗗙𘝞𗗚𗼑𗼑', 'The net was spread over the water.', upos='VERB')
        selected = select_examples(self.entry, [bad, wrong, good])
        self.assertEqual(selected[0]['key'], 'good')
        self.assertNotIn('wrong', [c['key'] for c in selected])

    def test_no_padding_or_duplicates(self):
        a = candidate('a', '𗺞𗗙𘝞𗗚𗼑𘞗', 'They spread the net over the water.')
        b = candidate('b', '𗺞𗗙𘝞𗗚𘞗𗼑', 'They spread the net over the water.')
        self.assertEqual(len(select_examples(self.entry, [a, b])), 1)
        self.assertEqual(select_examples(self.entry, []), [])

    def test_work_diversity_is_soft(self):
        pool = [candidate(str(i), '𗺞𗗙𘝞𗗚𗼑'+chr(0x17000+i), f'The net is used near water {i}.') for i in range(3)]
        self.assertEqual(len(select_examples(self.entry, pool)), 3)
        extra = candidate('other', '𗺞𗗙𘝞𗗚𗼑𗼑', 'They put the net into water.', document='b')
        selected = select_examples(self.entry, pool + [extra])
        self.assertIn('b', [c['document_id'] for c in selected])

    def test_gloss_and_line_excluded(self):
        a = candidate('a', '𗺞𗗙𘝞𗗚𗼑𘞗', 'net of writing sea moon seed')
        a['translations'][0]['kind'] = 'interlinear_gloss'
        self.assertFalse(eligible(a, prepare_entry(self.entry)))
        a['translations'][0]['kind'] = 'translation'
        a['type'] = 'transcription_line'
        self.assertFalse(eligible(a, prepare_entry(self.entry)))

    def test_exported_examples(self):
        data = ROOT / 'docs/data'
        entries = json.loads(gzip.decompress((data/'dictionary.json.gz').read_bytes()))
        shards = {i: json.loads(gzip.decompress((data/f'examples-{i:02x}.json.gz').read_bytes())) for i in range(32)}
        self.assertEqual(len(entries), 6145)
        for entry in entries:
            self.assertLessEqual(len(entry['examples']), 3)
            originals, translations = set(), set()
            for key in entry['examples']:
                row = shards[int(key[-2:],16)%32][key]
                self.assertIn(entry['form'], row['text'])
                self.assertNotEqual(row['type'], 'transcription_line')
                self.assertNotIn(row['text'], originals)
                originals.add(row['text'])
                self.assertTrue(row['translations'])
                self.assertTrue(all(t['kind']!='interlinear_gloss' for t in row['translations']))
        net = next(e for e in entries if e['form']=='𗺞')
        self.assertEqual(len(net['examples']), 3)


if __name__ == '__main__':
    unittest.main()
