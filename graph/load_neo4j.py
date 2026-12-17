"""Loads the 7 October GraphRAG into Neo4j (5.13+ or Aura).

  1. schema:    graph/cypher/00_schema.cypher (constraints, vector and full-text indexes)
  2. passages:  26,020 :Chunk nodes with text, page and a 384-dim embedding (multilingual-e5-small),
                (:Source)-[:HAS_CHUNK]->(:Chunk), (:Chunk)-[:NEXT]->(:Chunk)
  3. ontology:  nodes and relationships from graph/data/kg.json (built by build_graph.py)

Connection details come from environment variables; whatever is missing is asked for in the terminal
(the password with hidden input). Every node this script writes gets kg = 'oct7', so the graph can share
a database with other graphs (e.g. the MRFPS pilot graph):
  NEO4J_URI       e.g. neo4j+s://xxxxxxxx.databases.neo4j.io  or  neo4j://localhost:7687
  NEO4J_USERNAME  default neo4j
  NEO4J_PASSWORD
  NEO4J_DATABASE  default neo4j

Run:   pip install neo4j numpy
       python graph/load_neo4j.py              # everything
       python graph/load_neo4j.py --no-chunks  # ontology only (fast; passages already loaded)
Safe to run again: every write is a MERGE.
"""
import argparse
import json
import os
import re
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
from neo4j import GraphDatabase

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data" if (ROOT / "site" / "data").exists() else ROOT / "data"  # local tree or the repo


def batches(rows, n):
    for i in range(0, len(rows), n):
        yield rows[i:i + n]


def run(driver, db, query, rows, size, label):
    t, done = time.time(), 0
    for b in batches(rows, size):
        driver.execute_query(query, rows=b, database_=db)
        done += len(b)
        print(f"\r  {label}: {done}/{len(rows)}", end="", flush=True)
    print(f"  ({time.time() - t:.0f}s)")


def schema(driver, db):
    text = (ROOT / "graph" / "cypher" / "00_schema.cypher").read_text(encoding="utf-8")
    text = re.sub(r"//[^\n]*", "", text)
    for stmt in [s.strip() for s in text.split(";") if s.strip()]:
        driver.execute_query(stmt, database_=db)
    print("schema: ok")


def chunks(driver, db, with_vectors):
    docs = json.loads((DATA / "docs.json").read_text(encoding="utf-8"))["docs"]
    meta = json.loads((DATA / "meta.json").read_text(encoding="utf-8"))
    rows = []
    for s in range((meta["chunks"] + meta["shard"] - 1) // meta["shard"]):
        rows += json.loads((DATA / "chunks" / f"{s:03}.json").read_text(encoding="utf-8"))
    vec = None
    if with_vectors:
        vec = np.fromfile(DATA / "vec.bin", dtype=np.int8).reshape(meta["chunks"], meta["dims"]).astype(np.float32) / 127.0
    out = []
    for i, (d, p, t) in enumerate(rows):
        r = {"id": i, "doc": f"SRC-{d + 1:03d}", "page": p, "text": t, "lang": docs[d].get("l", "he")}
        if vec is not None:
            r["emb"] = [round(float(x), 4) for x in vec[i]]
        out.append(r)
    run(driver, db, """
        UNWIND $rows AS row
        MERGE (c:Chunk {chunk_id: row.id})
        SET c.kg = 'oct7', c.doc = row.doc, c.page = row.page, c.text = row.text, c.lang = row.lang,
            c.embedding = row.emb
        WITH c, row
        MATCH (s:Source {node_id: row.doc})
        MERGE (s)-[:HAS_CHUNK]->(c)""", out, 500, "passages")
    nxt = [{"a": i, "b": i + 1} for i in range(len(rows) - 1) if rows[i][0] == rows[i + 1][0]]
    run(driver, db, """
        UNWIND $rows AS row
        MATCH (a:Chunk {chunk_id: row.a}), (b:Chunk {chunk_id: row.b})
        MERGE (a)-[:NEXT]->(b)""", nxt, 2000, "NEXT")


def ontology(driver, db, kg):
    by_label = defaultdict(list)
    for n in kg["nodes"]:
        by_label[n["label"]].append({k: v for k, v in n.items() if k != "label"})
    for label, rows in by_label.items():
        run(driver, db, f"UNWIND $rows AS row MERGE (n:`{label}` {{node_id: row.node_id}}) SET n += row, n.kg = 'oct7'",
            rows, 1000, label)


def relationships(driver, db, kg, with_chunks):
    groups = defaultdict(list)
    for r in kg["rels"]:
        a = ("Chunk", r["from_chunk"]) if "from_chunk" in r else (r["from_label"], r["from"])
        b = ("Chunk", r["to_chunk"]) if "to_chunk" in r else (r["to_label"], r["to"])
        if not with_chunks and "Chunk" in (a[0], b[0]):
            continue
        groups[(a[0], r["type"], b[0])].append({"a": a[1], "b": b[1], "p": r["props"]})
    for (fl, t, tl), rows in groups.items():
        ka = "chunk_id" if fl == "Chunk" else "node_id"
        kb = "chunk_id" if tl == "Chunk" else "node_id"
        run(driver, db, f"""
            UNWIND $rows AS row
            MATCH (a:`{fl}` {{{ka}: row.a}}), (b:`{tl}` {{{kb}: row.b}})
            MERGE (a)-[r:`{t}`]->(b) SET r += row.p""", rows, 2000, f"{fl}-{t}->{tl}")


def connection():
    """URI, auth and database from the environment; asks in the terminal for what is missing.
    The password is read with getpass (not echoed, not stored)."""
    import getpass
    uri = os.environ.get("NEO4J_URI") or input("NEO4J_URI (e.g. neo4j+s://xxxx.databases.neo4j.io): ").strip()
    user = os.environ.get("NEO4J_USERNAME") or input("NEO4J_USERNAME [neo4j]: ").strip() or "neo4j"
    pwd = os.environ.get("NEO4J_PASSWORD") or getpass.getpass("NEO4J_PASSWORD: ")
    db = os.environ.get("NEO4J_DATABASE") or "neo4j"
    return uri, (user, pwd), db


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-chunks", action="store_true", help="skip passages and their relationships")
    ap.add_argument("--no-vectors", action="store_true", help="load passages without embeddings")
    a = ap.parse_args()
    uri, auth, db = connection()
    kg = json.loads((ROOT / "graph" / "data" / "kg.json").read_text(encoding="utf-8"))
    with GraphDatabase.driver(uri, auth=auth) as driver:
        driver.verify_connectivity()
        print("connected:", uri)
        schema(driver, db)
        ontology(driver, db, kg)  # Source nodes must exist before passages attach to them
        if not a.no_chunks:
            chunks(driver, db, not a.no_vectors)
        relationships(driver, db, kg, not a.no_chunks)
        recs, _, _ = driver.execute_query(
            "MATCH (n {kg: 'oct7'}) WITH labels(n)[0] AS label, count(*) AS n RETURN label, n ORDER BY n DESC", database_=db)
        for r in recs:
            print(f"  {r['label']}: {r['n']}")


if __name__ == "__main__":
    main()
