"""Build the static search index for the 7 October document collection.

Reads the OCR text files (one per PDF, with "===== עמוד N =====" page markers)
from the two Drive folders and writes, under ../site/data/:

  docs.json            document list: title, folder, language, pages, chunk range
  chunks/NNN.json      chunk texts in shards of SHARD chunks: [doc, page, text]
  lex/XX.json          BM25 postings, sharded by term hash: {term: [[chunk, tf], ...]}
  lex/meta.json        chunk lengths and corpus stats for BM25
  vec.bin              int8 multilingual-e5-small vectors, one row per chunk
  meta.json            build info (model, dims, counts)

Usage:  python build_index.py "<root folder>"
"""
import json
import re
import sys
import zlib
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(sys.argv[1])
FOLDERS = ["דוחות מבקר המדינה - חרבות ברזל", "מסמכים ומחקרים אחרים"]
OUT = Path(__file__).resolve().parent.parent / "site" / "data"
MODEL = "intfloat/multilingual-e5-small"
WIN, STRIDE, SHARD, LEX_SHARDS = 140, 115, 400, 128
PAGE = re.compile(r"^===== עמוד (\d+) =====\s*$", re.M)
WORD = re.compile(r"[A-Za-z0-9א-ת]+(?:[\"'״׳][א-ת]+)?")
PREFIX = set("והבלמשכ")
STOP = set("של את על עם אל כי לא גם או אם הוא היא הם הן זה זו זאת אשר כל בין לפי כמו יותר רק עד אך מן the of and to in a is for on that by with as are be this was".split())


def pages_of(text):
    parts = PAGE.split(text)
    for i in range(1, len(parts) - 1, 2):
        yield int(parts[i]), parts[i + 1]


def clean(t):
    t = re.sub(r"[‎‏﻿]", "", t)
    return re.sub(r"\s+", " ", t).strip()


def useful(t):
    letters = sum(c.isalpha() for c in t)
    heb = sum("א" <= c <= "ת" for c in t)
    lat = sum("a" <= c.lower() <= "z" for c in t)
    return letters >= 120 and (heb + lat) / max(letters, 1) > 0.85 and letters / max(len(t), 1) > 0.55


def terms(text):
    """Index terms with light Hebrew normalisation (prefixes, OCR'd gershayim)."""
    out = []
    for w in WORD.findall(text.lower()):
        w = re.sub("[\"'״׳]", "", w)
        if len(w) < 2 or w in STOP:
            continue
        v = {w}
        m = re.fullmatch(r"([א-ת]{1,4})יי([א-ת])", w)
        if m:  # יוייר -> יור (OCR read the gershayim as יי)
            v.add(m.group(1) + m.group(2))
        for x in list(v):
            if len(x) > 3 and x[0] in PREFIX:
                v.add(x[1:])
                if len(x) > 4 and x[1] in PREFIX:
                    v.add(x[2:])
        out.extend(v)
    return out


def main():
    docs, chunks = [], []
    for folder in FOLDERS:
        for f in sorted((ROOT / folder).glob("*.txt")):
            raw = f.read_text(encoding="utf-8", errors="replace")
            lang = "en" if "OCR (eng" in raw[:120] else "he"
            first = len(chunks)
            npages = 0
            for n, body in pages_of(raw):
                npages = max(npages, n)
                words = clean(body).split()
                for s in range(0, max(len(words) - 20, 1), STRIDE):
                    t = " ".join(words[s:s + WIN])
                    if useful(t):
                        chunks.append((len(docs), n, t))
            docs.append({"t": f.stem, "g": FOLDERS.index(folder), "l": lang, "p": npages, "c": [first, len(chunks)]})
            print(f"{len(docs):3} {len(chunks) - first:5} {f.stem[:70]}", flush=True)
    print("chunks", len(chunks))

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "chunks").mkdir(exist_ok=True)
    (OUT / "lex").mkdir(exist_ok=True)
    (OUT / "docs.json").write_text(json.dumps({"folders": FOLDERS, "docs": docs}, ensure_ascii=False), encoding="utf-8")
    for i in range(0, len(chunks), SHARD):
        part = [[d, p, t] for d, p, t in chunks[i:i + SHARD]]
        (OUT / "chunks" / f"{i // SHARD:03}.json").write_text(json.dumps(part, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    post = defaultdict(list)
    lens = []
    for cid, (_, _, t) in enumerate(chunks):
        tf = Counter(terms(t))
        lens.append(sum(tf.values()))
        for w, c in tf.items():
            post[w].append([cid, c])
    shards = defaultdict(dict)
    for w, p in post.items():
        if len(p) > 1 or len(w) > 2:
            shards[zlib.crc32(w.encode()) % LEX_SHARDS][w] = p
    for k, d in shards.items():
        (OUT / "lex" / f"{k:03}.json").write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (OUT / "lex" / "meta.json").write_text(json.dumps({"n": len(chunks), "avg": sum(lens) / len(lens), "len": lens, "shards": LEX_SHARDS}, separators=(",", ":")), encoding="utf-8")
    print("terms", len(post))

    from sentence_transformers import SentenceTransformer
    import torch
    torch.set_num_threads(8)
    model = SentenceTransformer(MODEL, device="cpu", local_files_only=True)
    model.max_seq_length = 256
    emb = model.encode(["passage: " + t for _, _, t in chunks], batch_size=64, normalize_embeddings=True,
                       show_progress_bar=True, convert_to_numpy=True)
    q = np.clip(np.round(emb * 127 / np.abs(emb).max()), -127, 127).astype(np.int8)
    q.tofile(OUT / "vec.bin")
    (OUT.parent / "data" / "meta.json").write_text(json.dumps({
        "model": MODEL, "browserModel": "Xenova/multilingual-e5-small", "dims": int(q.shape[1]),
        "chunks": len(chunks), "docs": len(docs), "shard": SHARD, "window": WIN, "stride": STRIDE,
    }), encoding="utf-8")
    print("vectors", q.shape)


if __name__ == "__main__":
    main()
