// 7 October GraphRAG – example queries (Neo4j Browser / Bloom / cypher-shell).
// Every node of this graph has kg = 'oct7'.

// 1. What is in the graph
MATCH (n {kg: 'oct7'}) RETURN labels(n)[0] AS label, count(*) AS nodes ORDER BY nodes DESC;

// 2. The organizations with the most critical / high findings
MATCH (f:Finding {kg: 'oct7'})-[:CONCERNS]->(o:Organization)
WHERE f.severity IN ['CRITICAL', 'HIGH']
RETURN o.name_he AS organization, count(f) AS findings,
       sum(CASE f.severity WHEN 'CRITICAL' THEN 1 ELSE 0 END) AS critical
ORDER BY findings DESC LIMIT 20;

// 3. Finding types across all reports (where do failures cluster?)
MATCH (f:Finding {kg: 'oct7'})
RETURN f.finding_type AS type, count(*) AS n, collect(DISTINCT f.severity) AS severities
ORDER BY n DESC;

// 4. Findings that repeat earlier audits (lessons that were not learned)
MATCH (a:AfterActionReview)-[:PRODUCES]->(f:Finding {kg: 'oct7'})
WHERE f.repeat_of IS NOT NULL OR f.finding_type = 'GAP_REPEAT_FINDING'
RETURN a.name_he AS report, f.statement_he AS finding, f.repeat_of AS repeats, f.page AS page;

// 5. Warnings issued before 7 October, and whether anyone acted on them
MATCH (w:EarlyWarning {kg: 'oct7'})-[:PRECEDED]->(:Incident {node_id: 'INC-2023-01'})
OPTIONAL MATCH (w)-[:ISSUED_BY]->(o:Organization)
OPTIONAL MATCH (a:AfterActionReview)-[:DOCUMENTS]->(w)
RETURN w.year AS year, o.name_he AS by, w.statement_he AS warning, w.acted_upon AS acted_upon, a.name_he AS report
ORDER BY year;

// 6. Planning assumptions the attack and the war refuted
MATCH (:Incident {node_id: 'INC-2023-01'})-[t:TESTED]->(s:Assumption)
WHERE t.outcome = 'REFUTED'
OPTIONAL MATCH (a:AfterActionReview)-[:DOCUMENTS]->(s)
RETURN s.statement_he AS assumption, s.criticality AS criticality, a.name_he AS report;

// 7. Cross-report view of one body: everything said about Home Front Command
MATCH (o:Organization {node_id: 'ORG-HFC'})<-[:CONCERNS]-(f:Finding)<-[:PRODUCES]-(a:AfterActionReview)
OPTIONAL MATCH (r:Recommendation)-[:ADDRESSES]->(f)
RETURN a.name_he AS report, f.severity AS severity, f.statement_he AS finding, collect(r.statement_he) AS recommendations
ORDER BY severity;

// 8. Evacuation findings by phase (PHS-0 preparedness … PHS-6 rehabilitation)
MATCH (f:Finding {kg: 'oct7'})-[:IN_PHASE]->(p:EvacuationPhase)
RETURN p.node_id AS phase, p.name_he AS name, count(f) AS findings,
       collect(f.statement_he)[..3] AS examples
ORDER BY phase;

// 9. A community and everything connected to it
MATCH (c:Community {kg: 'oct7'}) WHERE c.name_he = 'בארי'
OPTIONAL MATCH (f:Finding)-[:LOCATED_AT]->(c)
OPTIONAL MATCH (ch:Chunk)-[:MENTIONS]->(c)
RETURN c.name_he, collect(DISTINCT f.statement_he) AS findings, count(DISTINCT ch) AS passages;

// 10. Recommendations directed at a body, with the finding and the page to check
MATCH (r:Recommendation {kg: 'oct7'})-[:DIRECTED_TO]->(o:Organization {node_id: 'ORG-NEMA'})
OPTIONAL MATCH (r)-[:ADDRESSES]->(f:Finding)
OPTIONAL MATCH (r)-[:EVIDENCED_IN]->(c:Chunk)<-[:HAS_CHUNK]-(s:Source)
RETURN r.statement_he AS recommendation, collect(DISTINCT f.statement_he) AS findings, s.name_he AS source, c.page AS page;

// 11. Bodies that appear together in findings (coordination problems)
MATCH (o1:Organization)<-[:CONCERNS]-(f:Finding {kg: 'oct7'})-[:CONCERNS]->(o2:Organization)
WHERE o1.node_id < o2.node_id AND f.finding_type IN ['GAP_COORDINATION', 'MISSING_SINGLE_OWNER', 'GAP_INFORMATION_SHARING']
RETURN o1.name_he, o2.name_he, count(f) AS shared_findings ORDER BY shared_findings DESC LIMIT 20;

// ---------- GraphRAG retrieval (the pattern graphrag_query.py uses) ----------

// 12. Keyword search over passages, then up to the report and its findings
CALL db.index.fulltext.queryNodes('oct7_chunk_text', 'מפונים AND רישום', {limit: 10}) YIELD node AS c, score
MATCH (s:Source)-[:HAS_CHUNK]->(c)
MATCH (a:AfterActionReview)-[:HAS_VERSION]->(s)
OPTIONAL MATCH (f:Finding)-[:EVIDENCED_IN]->(c)
RETURN s.name_he AS source, c.page AS page, score, left(c.text, 160) AS passage, collect(f.statement_he) AS findings;

// 13. Semantic search: pass a 384-dim query vector made with multilingual-e5-small ("query: " prefix)
//     :param v => [ ... 384 floats ... ]
CALL db.index.vector.queryNodes('oct7_chunk_embedding', 10, $v) YIELD node AS c, score
MATCH (s:Source)-[:HAS_CHUNK]->(c)
OPTIONAL MATCH (c)-[:MENTIONS]->(e)
RETURN s.name_he, c.page, score, left(c.text, 160) AS passage, collect(DISTINCT e.name_he) AS mentions;

// 14. Search the extracted statements directly
CALL db.index.fulltext.queryNodes('oct7_statement_text', 'מיגון') YIELD node, score
RETURN labels(node)[0] AS kind, node.node_id AS id, node.statement_he AS statement, score LIMIT 20;
