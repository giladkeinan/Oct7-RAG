"""GraphRAG over the 7 October graph in Neo4j.

  1. Retrieve passages: vector search (multilingual-e5-small) + full-text search, fused with RRF.
  2. Expand through the graph: the report each passage comes from, the findings and recommendations
     anchored to it (EVIDENCED_IN), findings of the same report about the organizations the passage
     mentions, the recommendations that address those findings, and key figures.
  3. Optionally (--answer) ask Claude for an answer grounded only in that context, with citations.

Environment: NEO4J_URI, NEO4J_USERNAME, NEO4J_PASSWORD, NEO4J_DATABASE (as in load_neo4j.py).
For --answer: Anthropic credentials (`ant auth login`, or ANTHROPIC_API_KEY).

Run:   pip install neo4j sentence-transformers anthropic
       python graph/graphrag_query.py "מה נמצא על רישום המפונים?"
       python graph/graphrag_query.py "מה נמצא על רישום המפונים?" --answer
"""
import argparse
import json
import os
import re

from neo4j import GraphDatabase

RRF_K = 60


def embed(question):
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer("intfloat/multilingual-e5-small")
    return model.encode(["query: " + question], normalize_embeddings=True)[0].tolist()


def lucene(question):
    """A safe Lucene query: plain words OR-ed together."""
    words = [w for w in re.findall(r"[\w\"״׳']+", question) if len(w) > 1]
    words = [re.sub(r"[\"״׳']", "", w) for w in words]
    return " OR ".join(w for w in words if w) or "*"


def retrieve(driver, db, question, k, pool=40):
    vec, _, _ = driver.execute_query(
        "CALL db.index.vector.queryNodes('oct7_chunk_embedding', $n, $v) YIELD node, score "
        "RETURN node.chunk_id AS id ORDER BY score DESC",
        n=pool, v=embed(question), database_=db)
    txt, _, _ = driver.execute_query(
        "CALL db.index.fulltext.queryNodes('oct7_chunk_text', $q, {limit: $n}) YIELD node, score "
        "RETURN node.chunk_id AS id ORDER BY score DESC",
        q=lucene(question), n=pool, database_=db)
    score = {}
    for lst in ([r["id"] for r in vec], [r["id"] for r in txt]):
        for rank, cid in enumerate(lst):
            score[cid] = score.get(cid, 0) + 1 / (RRF_K + rank + 1)
    return [cid for cid, _ in sorted(score.items(), key=lambda x: -x[1])][:k]


PASSAGES = """
UNWIND $ids AS id
MATCH (s:Source)-[:HAS_CHUNK]->(c:Chunk {chunk_id: id})
MATCH (a:AfterActionReview)-[:HAS_VERSION]->(s)
OPTIONAL MATCH (c)-[:MENTIONS]->(e)
RETURN c.chunk_id AS id, c.page AS page, c.text AS text, s.name_he AS source, s.locator AS link,
       a.node_id AS review_id, a.name_he AS review, collect(DISTINCT e.name_he)[..12] AS mentions
"""

STATEMENTS = """
UNWIND $ids AS id
MATCH (s:Source)-[:HAS_CHUNK]->(c:Chunk {chunk_id: id})
MATCH (a:AfterActionReview)-[:HAS_VERSION]->(s)
CALL {
  WITH c
  MATCH (f)-[:EVIDENCED_IN]->(c) WHERE f:Finding OR f:Recommendation OR f:EarlyWarning OR f:Claim
  RETURN f, 3 AS w
  UNION
  WITH c, a
  MATCH (c)-[:MENTIONS]->(o:Organization)<-[:CONCERNS]-(f:Finding)<-[:PRODUCES]-(a)
  RETURN f, 1 AS w
}
WITH f, sum(w) AS weight
ORDER BY weight DESC LIMIT $limit
OPTIONAL MATCH (f)-[:CONCERNS|DIRECTED_TO]->(o:Organization)
OPTIONAL MATCH (r:Recommendation)-[:ADDRESSES]->(f)
OPTIONAL MATCH (f)-[:QUANTIFIED_BY]->(q:KeyFigure)
OPTIONAL MATCH (f)-[:DERIVED_FROM]->(src:Source)
OPTIONAL MATCH (rev:AfterActionReview)-[:PRODUCES|DOCUMENTS]->(f)
RETURN f.node_id AS id, labels(f)[0] AS kind, f.statement_he AS statement, f.severity AS severity,
       f.finding_type AS type, f.page AS page, src.name_he AS source, rev.name_he AS review,
       collect(DISTINCT o.name_he) AS orgs,
       collect(DISTINCT r.statement_he)[..3] AS recommendations,
       collect(DISTINCT CASE WHEN q IS NULL THEN NULL ELSE q.name_he + ': ' + toString(q.value) + ' ' + coalesce(q.unit, '') END) AS figures,
       weight
ORDER BY weight DESC
"""


def context(driver, db, ids, limit=25):
    p, _, _ = driver.execute_query(PASSAGES, ids=ids, database_=db)
    order = {cid: i for i, cid in enumerate(ids)}
    passages = sorted((r.data() for r in p), key=lambda r: order[r["id"]])
    s, _, _ = driver.execute_query(STATEMENTS, ids=ids, limit=limit, database_=db)
    return passages, [r.data() for r in s]


def render(passages, statements):
    out = ["# קטעים מהמסמכים"]
    for i, p in enumerate(passages, 1):
        out.append(f"[P{i}] {p['source']} · עמוד {p['page']} · דוח: {p['review']}\n{p['text']}")
    out.append("\n# ממצאים, המלצות והתרעות מהגרף")
    for st in statements:
        line = f"[{st['id']}] ({st['kind']}{', ' + st['severity'] if st.get('severity') else ''}) {st['statement']}"
        line += f" — {st['review']}, עמוד {st['page']}"
        if st["orgs"]:
            line += f" · גופים: {', '.join(st['orgs'])}"
        if st["figures"]:
            line += f" · נתונים: {'; '.join(st['figures'])}"
        for r in st["recommendations"]:
            line += f"\n    המלצה: {r}"
        out.append(line)
    return "\n\n".join(out)


SYSTEM = """אתה עוזר מחקר שעונה על שאלות על אסון 7 באוקטובר 2023 ומלחמת חרבות ברזל, על סמך דוחות מבקר המדינה ומסמכים נוספים.
ענה רק על סמך ההקשר שניתן: קטעים מהמסמכים ([P1], [P2]...) וצמתים מגרף הידע ([FND-..], [REC-..]...).
אחרי כל טענה ציין בסוגריים מרובעים את המקור או המקורות שעליהם היא נשענת. אם ההקשר לא מספיק כדי לענות, אמור זאת במפורש ואל תשלים מידע מידיעה כללית.
הטקסט הופק ב-OCR, ולכן מספרים עלולים להיות משובשים: אם מספר נראה לא סביר או סותר, ציין זאת.
ענה בשפת השאלה, בקצרה ובענייניות."""


def answer(question, ctx):
    import anthropic
    client = anthropic.Anthropic()
    with client.beta.messages.stream(
        model="claude-opus-5-5",
        max_tokens=16000,
        output_config={"effort": "medium"},
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",  # on a policy decline the API re-runs the request on a fallback model
        system=SYSTEM,
        messages=[{"role": "user", "content": f"{ctx}\n\n# השאלה\n{question}"}],
    ) as stream:
        msg = stream.get_final_message()
    if msg.stop_reason == "refusal":
        return "(הבקשה נדחתה על ידי המודל.)"
    return "".join(b.text for b in msg.content if b.type == "text")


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
    ap.add_argument("question")
    ap.add_argument("-k", type=int, default=8, help="passages to retrieve (default 8)")
    ap.add_argument("--answer", action="store_true", help="generate an answer with Claude")
    ap.add_argument("--json", action="store_true", help="print the retrieved context as JSON")
    a = ap.parse_args()
    uri, auth, db = connection()
    with GraphDatabase.driver(uri, auth=auth) as driver:
        ids = retrieve(driver, db, a.question, a.k)
        passages, statements = context(driver, db, ids)
    if a.json:
        print(json.dumps({"passages": passages, "statements": statements}, ensure_ascii=False, indent=1))
        return
    ctx = render(passages, statements)
    print(answer(a.question, ctx) if a.answer else ctx)


if __name__ == "__main__":
    main()
