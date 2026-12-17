// 7 October GraphRAG – schema (Neo4j 5.13+ / Aura). Safe to run again.
// Every ontology node carries node_id (unique); text chunks carry chunk_id.

CREATE CONSTRAINT oct7_chunk_id IF NOT EXISTS FOR (n:Chunk) REQUIRE n.chunk_id IS UNIQUE;
CREATE CONSTRAINT oct7_source_id IF NOT EXISTS FOR (n:Source) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT oct7_aar_id IF NOT EXISTS FOR (n:AfterActionReview) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT oct7_incident_id IF NOT EXISTS FOR (n:Incident) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT oct7_org_id IF NOT EXISTS FOR (n:Organization) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT oct7_community_id IF NOT EXISTS FOR (n:Community) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT oct7_region_id IF NOT EXISTS FOR (n:Region) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT oct7_domain_id IF NOT EXISTS FOR (n:Domain) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT oct7_group_id IF NOT EXISTS FOR (n:PopulationGroup) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT oct7_phase_id IF NOT EXISTS FOR (n:EvacuationPhase) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT oct7_finding_id IF NOT EXISTS FOR (n:Finding) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT oct7_gap_id IF NOT EXISTS FOR (n:Gap) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT oct7_rec_id IF NOT EXISTS FOR (n:Recommendation) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT oct7_claim_id IF NOT EXISTS FOR (n:Claim) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT oct7_warning_id IF NOT EXISTS FOR (n:EarlyWarning) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT oct7_assumption_id IF NOT EXISTS FOR (n:Assumption) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT oct7_law_id IF NOT EXISTS FOR (n:LegalBasis) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT oct7_system_id IF NOT EXISTS FOR (n:InformationSystem) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT oct7_program_id IF NOT EXISTS FOR (n:GovernmentProgram) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT oct7_figure_id IF NOT EXISTS FOR (n:KeyFigure) REQUIRE n.node_id IS UNIQUE;
CREATE CONSTRAINT oct7_lesson_id IF NOT EXISTS FOR (n:Lesson) REQUIRE n.node_id IS UNIQUE;

CREATE INDEX oct7_chunk_doc IF NOT EXISTS FOR (n:Chunk) ON (n.doc, n.page);
CREATE INDEX oct7_finding_type IF NOT EXISTS FOR (n:Finding) ON (n.finding_type, n.severity);
CREATE INDEX oct7_community_name IF NOT EXISTS FOR (n:Community) ON (n.name_he);
CREATE INDEX oct7_org_name IF NOT EXISTS FOR (n:Organization) ON (n.name_he);

// Semantic search over passages: multilingual-e5-small, 384 dims, cosine.
CREATE VECTOR INDEX oct7_chunk_embedding IF NOT EXISTS
FOR (c:Chunk) ON (c.embedding)
OPTIONS { indexConfig: { `vector.dimensions`: 384, `vector.similarity_function`: 'cosine' } };

// Keyword search over passages and over the extracted statements.
CREATE FULLTEXT INDEX oct7_chunk_text IF NOT EXISTS FOR (c:Chunk) ON EACH [c.text];
CREATE FULLTEXT INDEX oct7_statement_text IF NOT EXISTS
FOR (n:Finding|Recommendation|Lesson|EarlyWarning|Assumption|Claim|Gap) ON EACH [n.name_he, n.statement_he];
