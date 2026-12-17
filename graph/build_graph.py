"""Builds the 7 October knowledge graph (nodes + relationships) from:
  - site/data/docs.json and site/data/chunks/*.json  (the RAG passages)
  - graph/extract/*.json                            (LLM extraction per report, see EXTRACTION_GUIDE.md)
  - graph/vocab.py                                  (controlled vocabularies, organization aliases)

Writes:
  graph/data/kg.json                        nodes and relationships (without the passage text and vectors)
  graph/cypher/10_knowledge_graph.cypher     the same graph as plain Cypher (no passages), for Neo4j Browser / cypher-shell

Run:  python graph/build_graph.py
"""
import json
import re
import sys
import zlib
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "build"))
sys.path.insert(0, str(ROOT / "graph"))
import titles  # noqa: E402
import vocab  # noqa: E402

DATA = ROOT / "site" / "data" if (ROOT / "site" / "data").exists() else ROOT / "data"  # local tree or the repo
OUT = ROOT / "graph" / "data"
CY = ROOT / "graph" / "cypher"
EXTRACTED = "AI_PROPOSED"

# Report sets that are the same review under another file name.
SAME_SET = {
    "2025.10-101-Mazon": "2025-102025.10-101-Mazon",
    "2026-Negev-ALL-Report": "2026-Negev",
    "2025-Security-Conception-FULL-Report": "2025-Security-Conception",
    "2025-Shilton-104-Response-NAGISH": "2025-Shilton-104-Response",
}
PART_OF = {  # chapters published as separate files
    "2025-Financial-and-Budgetary-102-A": "2025-Financial-and-Budgetary-102",
    "2025-Financial-and-Budgetary-102-B": "2025-Financial-and-Budgetary-102",
    "2025-Financial-and-Budgetary-102-C": "2025-Financial-and-Budgetary-102",
}


def h(s):
    return format(zlib.crc32(s.encode("utf-8")), "08x")


def clean(s):
    return re.sub(r"\s+", " ", (s or "").strip())


class Graph:
    def __init__(self):
        self.nodes = {}
        self.rels = {}

    def node(self, label, node_id, **props):
        props = {k: v for k, v in props.items() if v not in (None, "", [])}
        n = self.nodes.get(node_id)
        if n:
            for k, v in props.items():
                n["props"].setdefault(k, v)
            return node_id
        base = {"node_id": node_id, "version": "1.0"}
        base.update(props)
        self.nodes[node_id] = {"label": label, "props": base}
        return node_id

    def rel(self, a, t, b, **props):
        if a is None or b is None:
            return
        key = (a, t, b)
        props = {k: v for k, v in props.items() if v not in (None, "", [])}
        if key in self.rels:
            self.rels[key].update(props)
        else:
            self.rels[key] = props


def version_kind(t):
    if "Abstracts" in t:
        return "ABSTRACT_BOOK"
    if re.search(r"Taktzir.*EN|-EN$", t):
        return "ABSTRACT_EN"
    if "Taktzir" in t:
        return "ABSTRACT"
    if re.search(r"ALL-REPORT|All-Report|FULL-Report|-Book$", t, re.I):
        return "FULL_BOOK"
    return "REPORT"


TOKEN = re.compile(r"[א-תa-z0-9]+")


def toks(s):
    return {w for w in TOKEN.findall((s or "").lower()) if len(w) > 1}


def main():
    docs = json.loads((DATA / "docs.json").read_text(encoding="utf-8"))
    links = json.loads((DATA / "links.json").read_text(encoding="utf-8"))
    units = json.loads((ROOT / "graph" / "units.json").read_text(encoding="utf-8"))
    meta = json.loads((DATA / "meta.json").read_text(encoding="utf-8"))
    D = docs["docs"]
    by_name = {d["t"]: i for i, d in enumerate(D)}

    print("loading passages…")
    chunks = []
    for s in range((meta["chunks"] + meta["shard"] - 1) // meta["shard"]):
        chunks += json.loads((DATA / "chunks" / f"{s:03}.json").read_text(encoding="utf-8"))
    pages = defaultdict(list)  # (doc, page) -> [chunk ids]
    for i, (d, p, _) in enumerate(chunks):
        pages[(d, p)].append(i)
    ctoks = [toks(t) for _, _, t in chunks]

    g = Graph()

    # ---------- vocabularies ----------
    for code, (name, org_type, _) in vocab.ORGS.items():
        g.node("Organization", code, name_he=name, org_type=org_type, status="ACTIVE", created_by_type="HUMAN", epistemic_class="E")
    for code, name in vocab.DOMAINS.items():
        g.node("Domain", "DOM-" + code, name_he=name, code=code, status="ACTIVE", created_by_type="HUMAN")
    for code, name in vocab.GROUPS.items():
        g.node("PopulationGroup", "POP-" + code, name_he=name, group_type=code, status="ACTIVE", created_by_type="HUMAN")
    for code, (name, order) in vocab.PHASES.items():
        g.node("EvacuationPhase", code, name_he=name, phase_order=order, status="ACTIVE", created_by_type="HUMAN")
    g.node("Incident", "INC-2023-01", name_he="מתקפת הטרור ב-7 באוקטובר 2023 ומלחמת חרבות ברזל",
           name_en="The 7 October 2023 attack and the Swords of Iron war", started_at="2023-10-07",
           status="ACTIVE", created_by_type="HUMAN", epistemic_class="E")
    g.node("Incident", "INC-2023-02", name_he="פינוי האוכלוסייה מהדרום ומהצפון 2023–2025",
           name_en="Evacuation of communities in the south and north, 2023–2025", started_at="2023-10-07",
           status="ACTIVE", created_by_type="HUMAN", epistemic_class="E")

    def norm(name):
        name = name.replace("״", '"').replace("”", '"').replace("׳", "'")
        return clean(re.sub(r"\s*\([^)]*\)", "", name))

    known = {}
    for c, (n, _, al) in vocab.ORGS.items():
        for a in [n] + al:
            known[norm(a)] = c
    known.update({norm(k): v for k, v in vocab.ORG_FIXES.items() if v in vocab.ORGS and not k.startswith("ORG-")})
    la_prefix = re.compile(r"^(מועצה אזורית|המועצה האזורית|מועצה מקומית|עיריית|עירייה|מ\.א\.?)\s*")

    def org(code):
        """Resolves an organization reference from the extraction to a node id."""
        if not code:
            return None
        code = clean(code)
        if code in vocab.ORGS:
            return code
        if code.startswith("LA:"):
            name = clean(code[3:])
            core = la_prefix.sub("", norm(name))
            return g.node("Organization", "ORG-LA-" + h(core), name_he=core, org_type="LOCAL_AUTHORITY",
                          status="AI_ANALYZED", created_by_type=EXTRACTED)
        name = clean(code[4:] if code.startswith("NEW:") else code)
        if not name or name.upper() in ("NULL", "NONE"):
            return None
        if norm(name) in known:
            return known[norm(name)]
        if re.fullmatch(r"ORG-[A-Z_]+", name):  # a code the extractor made up
            name = vocab.ORG_FIXES.get(name, name)
            if name in vocab.ORGS:
                return name
        return g.node("Organization", "ORG-X-" + h(norm(name)), name_he=norm(name), status="AI_ANALYZED", created_by_type=EXTRACTED)

    place_names = {}

    def place(name):
        name = clean(name).strip("\"'״׳()")
        if len(name) < 2:
            return None
        label = "Region" if any(x in name for x in vocab.REGION_HINTS) else "Community"
        nid = ("REG-" if label == "Region" else "COM-") + h(name)
        place_names[name] = nid
        return g.node(label, nid, name_he=name, status="AI_ANALYZED", created_by_type=EXTRACTED)

    def anchor(doc_idx, page, quote, statement):
        """Finds the passage that holds the quote: same page first, then the whole document."""
        q = toks(quote) or toks(statement)
        if not q or doc_idx is None:
            return None, 0.0
        best, score = None, 0.0
        cand = [c for p in (page, (page or 0) - 1, (page or 0) + 1) for c in pages.get((doc_idx, p), [])]
        for c in cand:
            s = len(q & ctoks[c]) / len(q)
            if s > score:
                best, score = c, s
        if score < 0.5:
            a, b = D[doc_idx]["c"]
            for c in range(a, b):
                s = len(q & ctoks[c]) / len(q)
                if s > score + 0.15:
                    best, score = c, s
        return (best, round(score, 2)) if score >= 0.4 else (None, round(score, 2))

    # ---------- reports (AfterActionReview) and documents (Source) ----------
    def set_of(doc):
        if doc["g"] == 1:
            return doc["t"]
        k = titles.base(doc["t"])
        return SAME_SET.get(k, k)

    unit_of_set = {u["unit"]: u for u in units}
    aar_id = {}
    for i, u in enumerate(units, 1):
        aar_id[u["unit"]] = f"AAR-{i:02d}"
    extra = sorted({set_of(d) for d in D} - set(aar_id))
    for j, k in enumerate(extra, len(units) + 1):
        aar_id[k] = f"AAR-{j:02d}"

    for k, nid in aar_id.items():
        u = unit_of_set.get(k)
        title = u["title_he"] if u else (titles.SETS.get(k) or k)
        if k in PART_OF:
            title = titles.SETS.get(k, k)
        g.node("AfterActionReview", nid, name_he=title, set_key=k, status="AI_ANALYZED", created_by_type=EXTRACTED,
               review_type="STATE_COMPTROLLER" if k in titles.SETS else None)
        g.rel("INC-2023-01", "REVIEWED_BY", nid)
        if k in PART_OF:
            g.rel(nid, "PART_OF", aar_id[PART_OF[k]])

    for i, d in enumerate(D):
        sid = f"SRC-{i + 1:03d}"
        link = links.get(d["t"])
        g.node("Source", sid, name_he=d.get("h") or d["t"], file_name=d["t"], folder=docs["folders"][d["g"]],
               language=d.get("l", "he"), pages=d.get("p"), version_kind=version_kind(d["t"]),
               source_type="AUDIT_REPORT" if d["g"] == 0 else "RESEARCH",
               locator=f"https://drive.google.com/file/d/{link}/view" if link else None,
               source_rank=3, status="ACTIVE", created_by_type="HUMAN", epistemic_class="E")
        g.rel(aar_id[set_of(d)], "HAS_VERSION", sid)
        if d["g"] == 0:
            g.rel(sid, "ISSUED_BY", "ORG-SCO")

    # ---------- extraction ----------
    stats = Counter()
    for n, u in enumerate(units, 1):
        f = ROOT / u["out"]
        if not f.exists():
            stats["missing_units"] += 1
            continue
        try:
            x = json.loads(f.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            print("bad json", f, e)
            stats["bad_units"] += 1
            continue
        tag = f"{n:02d}"
        aid = aar_id[u["unit"]]
        src_doc = by_name.get(Path(u["path"]).stem)
        src_id = f"SRC-{src_doc + 1:03d}" if src_doc is not None else None
        rv = x.get("review") or {}
        rt = rv.get("review_type") if rv.get("review_type") in vocab.REVIEW_TYPES else None
        g.nodes[aid]["props"].update({k: v for k, v in {
            "review_type": rt, "published_at": rv.get("published_at"), "audit_period": rv.get("audit_period"),
            "description": clean(rv.get("summary_he")), "epistemic_class": "E"}.items() if v})
        issuer = org(rv.get("issuer"))
        if issuer and src_id:
            g.rel(src_id, "ISSUED_BY", issuer)
        for o in rv.get("audited_orgs") or []:
            g.rel(aid, "AUDITED", org(o))
        domains = [dm for dm in rv.get("domains") or [] if dm in vocab.DOMAINS]
        for dm in domains:
            g.rel(aid, "IN_DOMAIN", "DOM-" + dm)
        if "EVACUATION" in domains:
            g.rel("INC-2023-02", "REVIEWED_BY", aid)

        def evidence(nid, item, statement):
            c, s = anchor(src_doc, item.get("page"), item.get("quote"), statement)
            if src_id:
                g.rel(nid, "DERIVED_FROM", src_id, locator=f"עמוד {item.get('page')}" if item.get("page") else None)
            if c is not None:
                g.rel(nid, "EVIDENCED_IN", ("chunk", c), match_score=s)
                stats["anchored"] += 1
            else:
                stats["not_anchored"] += 1

        fid = {}
        for i, it in enumerate(x.get("findings") or [], 1):
            nid = f"FND-{tag}-{i:02d}"
            fid[it.get("key") or f"F{i}"] = nid
            st = clean(it.get("statement_he"))
            g.node("Finding", nid, name_he=st[:200], statement_he=st, finding_type=it.get("finding_type"),
                   severity=it.get("severity"), layer=it.get("layer"), gap_type=it.get("gap_type"),
                   repeat_of=it.get("repeat_of"), detected_by="AUDIT", page=it.get("page"), quote=it.get("quote"),
                   status="AI_ANALYZED", created_by_type=EXTRACTED, epistemic_class="E", confidence="MEDIUM")
            g.rel(aid, "PRODUCES", nid)
            evidence(nid, it, st)
            for o in it.get("orgs") or []:
                g.rel(nid, "CONCERNS", org(o))
            for p in it.get("places") or []:
                g.rel(nid, "LOCATED_AT", place(p))
            for gr in it.get("population_groups") or []:
                if gr in vocab.GROUPS:
                    g.rel(nid, "AFFECTS_GROUP", "POP-" + gr)
            for dm in it.get("domains") or []:
                if dm in vocab.DOMAINS:
                    g.rel(nid, "IN_DOMAIN", "DOM-" + dm)
            if it.get("phase") in vocab.PHASES:
                g.rel(nid, "IN_PHASE", it["phase"])
            for j, fg in enumerate(it.get("figures") or [], 1):
                if fg.get("value") in (None, ""):
                    continue
                fig = g.node("KeyFigure", f"FIG-{tag}-{i:02d}-{j}", name_he=clean(fg.get("measure_he"))[:200],
                             value=fg.get("value"), unit=fg.get("unit"), as_of=fg.get("as_of"),
                             status="AI_ANALYZED", created_by_type=EXTRACTED, epistemic_class="E")
                g.rel(nid, "QUANTIFIED_BY", fig)
            if it.get("gap_type"):
                gap = g.node("Gap", f"GAP-{tag}-{i:02d}", name_he=st[:200], gap_kind="READINESS", gap_type=it["gap_type"],
                             severity=it.get("severity"), gap_status="IDENTIFIED",
                             status="AI_ANALYZED", created_by_type=EXTRACTED, epistemic_class="I")
                g.rel(nid, "INDICATES_GAP", gap)

        for i, it in enumerate(x.get("recommendations") or [], 1):
            nid = f"REC-{tag}-{i:02d}"
            st = clean(it.get("action_he"))
            g.node("Recommendation", nid, name_he=st[:200], statement_he=st, recommended_action=st,
                   intervention_type=[t for t in it.get("intervention_type") or [] if t], urgency=it.get("urgency"),
                   recommendation_status="RECOMMENDED", page=it.get("page"), quote=it.get("quote"),
                   status="AI_ANALYZED", created_by_type=EXTRACTED, epistemic_class="E")
            g.rel(aid, "PRODUCES", nid)
            evidence(nid, it, st)
            for o in it.get("directed_to") or []:
                g.rel(nid, "DIRECTED_TO", org(o))
            for k in it.get("addresses") or []:
                if k in fid:
                    g.rel(nid, "ADDRESSES", fid[k])
                    gap = "GAP-" + fid[k][4:]
                    if gap in g.nodes:
                        g.rel(nid, "ADDRESSES", gap)

        for i, it in enumerate(x.get("positive_aspects") or [], 1):
            nid = f"CL-{tag}-{i:02d}"
            st = clean(it.get("statement_he"))
            g.node("Claim", nid, name_he=st[:200], statement_he=st, claim_type="STATE", claim_state="SUPPORTED",
                   page=it.get("page"), status="AI_ANALYZED", created_by_type=EXTRACTED, epistemic_class="E")
            g.rel(aid, "PRODUCES", nid)
            evidence(nid, it, st)
            for o in it.get("orgs") or []:
                g.rel(nid, "ABOUT", org(o))

        for i, it in enumerate(x.get("prior_warnings") or [], 1):
            nid = f"EW-{tag}-{i:02d}"
            st = clean(it.get("statement_he"))
            acted = it.get("acted_upon") or "UNKNOWN"
            g.node("EarlyWarning", nid, name_he=st[:200], statement_he=st, level="WARNING", year=it.get("year"),
                   acted_upon=acted, decision_recorded=acted in ("YES", "PARTIAL"), page=it.get("page"),
                   status="AI_ANALYZED", created_by_type=EXTRACTED, epistemic_class="E")
            g.rel(aid, "DOCUMENTS", nid)
            evidence(nid, it, st)
            by = it.get("by")
            if by:
                g.rel(nid, "ISSUED_BY", org(by))
            g.rel(nid, "PRECEDED", "INC-2023-01")

        for i, it in enumerate(x.get("assumptions") or [], 1):
            nid = f"ASM-{tag}-{i:02d}"
            st = clean(it.get("statement_he"))
            g.node("Assumption", nid, name_he=st[:200], statement_he=st, assumption_status=it.get("status") or "OPEN",
                   criticality=it.get("criticality"), page=it.get("page"),
                   status="AI_ANALYZED", created_by_type=EXTRACTED, epistemic_class="I")
            g.rel(aid, "DOCUMENTS", nid)
            g.rel("INC-2023-01", "TESTED", nid, outcome=it.get("status"))

        for it in x.get("legal_bases") or []:
            ref = clean(it.get("ref_he"))
            if not ref:
                continue
            bt = it.get("basis_type") or "DIRECTIVE"
            num = re.search(r"\d{3,5}", ref) if bt == "GOV_DECISION" else None
            nid = f"LAW-{bt}-{num.group(0)}" if num else f"LAW-{bt}-{h(ref)}"
            g.node("LegalBasis", nid, name_he=ref[:200], basis_type=bt, reference_number=num.group(0) if num else ref,
                   issued_year=it.get("year"), status="AI_ANALYZED", created_by_type=EXTRACTED, epistemic_class="E")
            g.rel(aid, "CITES", nid)

        for it in x.get("systems") or []:
            name = clean(it.get("name_he"))
            if not name:
                continue
            nid = g.node("InformationSystem", "SYS-" + h(name), name_he=name[:200],
                         status="AI_ANALYZED", created_by_type=EXTRACTED, epistemic_class="E")
            g.rel(aid, "EXAMINES", nid, issue_he=clean(it.get("issue_he")))
            g.rel(nid, "OPERATED_BY", org(it.get("operated_by")))

        for it in x.get("programs") or []:
            name = clean(it.get("name_he"))
            if not name:
                continue
            nid = g.node("GovernmentProgram", "PRG-" + h(name), name_he=name[:200], budget_nis=it.get("budget_nis"),
                         status="AI_ANALYZED", created_by_type=EXTRACTED, epistemic_class="E")
            g.rel(aid, "EXAMINES", nid)
            g.rel(nid, "LED_BY", org(it.get("owner")))

        for i, it in enumerate(x.get("lessons") or [], 1):
            nid = f"LSN-{tag}-{i:02d}"
            st = clean(it.get("statement_he"))
            g.node("Lesson", nid, name_he=st[:200], statement_he=st, learning_level=1,
                   status="AI_ANALYZED", created_by_type=EXTRACTED, epistemic_class="I")
            g.rel(aid, "PRODUCES", nid)
            for k in it.get("from") or []:
                if k in fid:
                    g.rel(nid, "LEARNED_FROM", fid[k])
        stats["units"] += 1

    # Local authorities govern the community or region of the same name.
    for nid, n in list(g.nodes.items()):
        if n["label"] == "Organization" and n["props"].get("org_type") == "LOCAL_AUTHORITY":
            core = re.sub(r"^(מועצה אזורית|המועצה האזורית|מועצה מקומית|עיריית|עירייה|מ\.א\.?)\s*", "", n["props"]["name_he"])
            if core in place_names:
                g.rel(nid, "GOVERNS", place_names[core])

    # ---------- mentions of organizations and places in every passage ----------
    print("finding mentions…")
    alias = {}
    for code, (_, _, names) in vocab.ORGS.items():
        if code in ("ORG-GOV", "ORG-SCO"):  # on (almost) every page: no signal
            continue
        for a in names:
            alias[a] = code
    for name, nid in place_names.items():
        if len(name) >= 3:
            alias.setdefault(name, nid)
    pats = sorted(alias, key=len, reverse=True)
    rx = re.compile(r"(?<![א-ת])[והבלמשכ]{0,2}(" + "|".join(re.escape(a) for a in pats) + r")(?![א-ת])")
    mentions = Counter()
    for i, (_, _, t) in enumerate(chunks):
        for m in rx.finditer(t.replace("״", '"').replace("”", '"')):
            mentions[(i, alias[m.group(1)])] += 1
    for (c, nid), k in mentions.items():
        g.rel(("chunk", c), "MENTIONS", nid, count=k)

    # ---------- write ----------
    OUT.mkdir(parents=True, exist_ok=True)
    nodes = [{"label": n["label"], **n["props"]} for n in g.nodes.values()]
    rels = []
    for (a, t, b), p in g.rels.items():
        r = {"type": t, "props": p}
        for side, v in (("from", a), ("to", b)):
            if isinstance(v, tuple):
                r[side + "_chunk"] = v[1]
            else:
                r[side] = v
                r[side + "_label"] = g.nodes[v]["label"]
        rels.append(r)
    (OUT / "kg.json").write_text(json.dumps({"nodes": nodes, "rels": rels}, ensure_ascii=False), encoding="utf-8")
    write_cypher(nodes, [r for r in rels if "from_chunk" not in r and "to_chunk" not in r])

    print("units:", stats["units"], "missing:", stats["missing_units"], "bad:", stats["bad_units"])
    print("anchored:", stats["anchored"], "not anchored:", stats["not_anchored"])
    print("nodes:", len(nodes), dict(Counter(n["label"] for n in nodes)))
    print("relationships:", len(rels), dict(Counter(r["type"] for r in rels)))


def lit(v):
    """A Cypher literal."""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, list):
        return "[" + ", ".join(lit(x) for x in v) + "]"
    if isinstance(v, dict):
        return mp(v)
    return "'" + str(v).replace("\\", "\\\\").replace("'", "\\'") + "'"


def mp(d):
    return "{" + ", ".join(f"{k}: {lit(v)}" for k, v in d.items()) + "}"


def write_cypher(nodes, rels, batch=200):
    CY.mkdir(parents=True, exist_ok=True)
    out = ["// 7 October knowledge graph – ontology nodes and relationships, without passages.",
           "// Generated by graph/build_graph.py. Run 00_schema.cypher first. Safe to run again (MERGE).",
           "// In cypher-shell: cypher-shell -f 10_knowledge_graph.cypher", ""]
    by_label = defaultdict(list)
    for n in nodes:
        by_label[n["label"]].append({k: v for k, v in n.items() if k != "label"})
    for label, rows in by_label.items():
        for i in range(0, len(rows), batch):
            out.append(f"UNWIND [{', '.join(mp(r) for r in rows[i:i + batch])}] AS row\n"
                       f"MERGE (n:`{label}` {{node_id: row.node_id}}) SET n += row, n.kg = 'oct7';\n")
    by_type = defaultdict(list)
    for r in rels:
        by_type[(r["from_label"], r["type"], r["to_label"])].append({"a": r["from"], "b": r["to"], "p": r["props"]})
    for (fl, t, tl), rows in by_type.items():
        for i in range(0, len(rows), batch):
            out.append(f"UNWIND [{', '.join(mp(r) for r in rows[i:i + batch])}] AS row\n"
                       f"MATCH (a:`{fl}` {{node_id: row.a}}), (b:`{tl}` {{node_id: row.b}})\n"
                       f"MERGE (a)-[r:`{t}`]->(b) SET r += row.p;\n")
    (CY / "10_knowledge_graph.cypher").write_text("\n".join(out), encoding="utf-8")


if __name__ == "__main__":
    main()
