# Tangut Dictionary Online

Search Tangut, meanings and Li Fanwen numbers. Each entry shows up to three automatically selected examples.

```bash
git clone https://github.com/wjhuah/TDO.git
cd TDO
python3 -m http.server 8020 --directory docs
```

Open http://localhost:8020.

To rebuild from the unified local corpus:

```bash
python3 build_site.py --database ../tdo_unified/corpus.sqlite
python3 -m unittest -v
```

`select_examples.py` follows the supplied CDO script's greedy selection idea: prefer translated examples, definition overlap and matching annotated POS; penalize long texts and repeated works; remove duplicate originals and translations. Tangut character count replaces Coptic spacing. Missing annotation stays unknown. Fragmentary text, physical transcription lines and gloss-only records are excluded. Fewer than three examples are shown when the eligible pool is small. Rules are a baseline, with no expert validation claimed.

Data: [MiCA](https://github.com/wjhuah/MiCA), [Open Tangut](https://github.com/imlooh/open-tangut) and the unified local corpus. Each example retains its work and location. Individual definitions link to their sources; original source terms continue to apply.

The Tangut site name `𗺞𗗙𘝞𗗚` is a modern proposed name: net + genitive + Sea of Writing. It is not an attested historical term for the Internet.
