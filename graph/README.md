# 7 October GraphRAG – Neo4j

A knowledge graph over the reports in this repository, built on the MRFPS ontology and extended for 7 October.
Ontology document (Hebrew): `ONTOLOGY_OCT7.html`.

## Load into Neo4j (5.13+ / Aura)

```
pip install neo4j numpy
python graph/load_neo4j.py          # asks for NEO4J_URI, user and password (or set NEO4J_URI / NEO4J_USER / NEO4J_PASSWORD)
```

Flags: `--no-chunks` (ontology graph only), `--no-vectors` (chunks without embeddings).
Without Python: run `cypher/00_schema.cypher` then `cypher/10_knowledge_graph.cypher` (graph without passages).
Every node carries `kg = 'oct7'`; indexes and constraints are prefixed `oct7_`.

## Query

```
python graph/graphrag_query.py "מה נמצא על היערכות פיקוד העורף לפינוי?"
python graph/graphrag_query.py --answer "..."   # adds a Claude answer with citations (needs ANTHROPIC_API_KEY or `ant auth login`)
```

More examples: `cypher/20_example_queries.cypher`.

## Rebuild

`extract/NN.json` – LLM extraction per report (see `EXTRACTION_GUIDE.md`, `units.json`).
`python graph/build_graph.py` → `data/kg.json` and `cypher/10_knowledge_graph.cypher`.
`python graph/ontology_doc.py` → `ONTOLOGY_OCT7.html`.

All extracted nodes are `created_by_type = AI_PROPOSED`, `status = AI_ANALYZED`: drafts for human review, not quotes. Numbers come from OCR and may be wrong; check them against the PDF (`Source.locator`).
