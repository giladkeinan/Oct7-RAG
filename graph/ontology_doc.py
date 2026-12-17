"""Writes graph/ONTOLOGY_OCT7.html – the 7 October ontology document (Hebrew), with counts from graph/data/kg.json.
The HTML is meant to be imported into Google Docs."""
import html
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "graph"))
import vocab  # noqa: E402

SRC_DOC = "https://docs.google.com/document/d/1rwjpDZaAZbB70uByGDuSYBpPMhpNgejIieQbexqIb3w/edit"

# label: (status, Hebrew name, id format, layer, key fields, meaning)
# status: ● as in MRFPS · ◐ MRFPS entity with new fields or usage · ✚ new
ENTITIES = [
    ("Chunk", "✚", "קטע טקסט", "chunk_id (מספר)", "טקסט",
     "text, page, doc, lang, embedding (384), kg",
     "קטע של כ-140 מילים מעמוד במסמך, עם וקטור multilingual-e5-small. יחידת השליפה של ה-RAG."),
    ("Source", "◐", "מקור", "SRC-nnn", "4",
     "file_name, folder, language, pages, version_kind, source_type, locator, source_rank",
     "קובץ אחד: דוח מלא, תקציר, תקציר באנגלית או ספר תקצירים. locator מפנה ל-PDF ב-Drive."),
    ("AfterActionReview", "◐", "ביקורת בדיעבד (דוח)", "AAR-nn", "9",
     "review_type, published_at, audit_period, description, set_key",
     "דוח אחד על כל גרסאותיו. קורא ל-Source דרך HAS_VERSION. מבקר המדינה, ועדה, מחקר, מרכז המחקר של הכנסת."),
    ("Incident", "◐", "אירוע", "INC-2023-01/02", "9",
     "started_at, name_he, name_en",
     "INC-2023-01: מתקפת 7 באוקטובר ומלחמת חרבות ברזל. INC-2023-02: הפינוי 2023–2025."),
    ("Finding", "◐", "ממצא", "FND-<דוח>-<nn>", "1–9",
     "statement_he, finding_type, severity, layer, gap_type, repeat_of, detected_by=AUDIT, page, quote",
     "ממצא של הביקורת, מעוגן לעמוד ולקטע (EVIDENCED_IN). layer = השכבה במודל שבה נמצא הכשל."),
    ("Gap", "●", "פער", "GAP-<דוח>-<nn>", "5",
     "gap_kind, gap_type, severity, gap_status=IDENTIFIED",
     "נגזר מממצא שמתאר פער בין נדרש למצוי (INDICATES_GAP)."),
    ("Recommendation", "●", "המלצה", "REC-<דוח>-<nn>", "8",
     "statement_he, intervention_type, urgency, recommendation_status=RECOMMENDED, page, quote",
     "המלצת הביקורת, עם הגופים שאליהם היא מופנית והממצאים שבהם היא מטפלת."),
    ("Claim", "◐", "טענה", "CL-<דוח>-<nn>", "4",
     "statement_he, claim_type=STATE, claim_state=SUPPORTED",
     "היבט חיובי שהביקורת מצאה. ABOUT מצביע על הגוף."),
    ("EarlyWarning", "◐", "התרעה מוקדמת", "EW-<דוח>-<nn>", "6",
     "statement_he, year, acted_upon (YES/PARTIAL/NO/UNKNOWN), decision_recorded",
     "התרעה או המלצה שניתנה לפני 7 באוקטובר. PRECEDED מקשר לאירוע."),
    ("Assumption", "●", "הנחה", "ASM-<דוח>-<nn>", "7",
     "statement_he, assumption_status, criticality",
     "הנחת תכנון. האירוע בודק אותה: (Incident)-[:TESTED {outcome}]->(Assumption)."),
    ("Lesson", "●", "לקח", "LSN-<דוח>-<nn>", "9",
     "statement_he, learning_level=1",
     "לקח שה-AI חילץ מהממצאים. נשאר ברמה 1 (זוהה) עד אישור אדם."),
    ("KeyFigure", "✚", "נתון מפתח", "FIG-<דוח>-<nn>-<n>", "3–4",
     "value, unit, name_he (מה נמדד), as_of",
     "מספר שהביקורת מציגה (מפונים, תקציב, ימים, אחוזים), כפי שנכתב. QUANTIFIED_BY מהממצא."),
    ("Organization", "◐", "גוף", "ORG-<קוד> / ORG-LA-<hash> / ORG-X-<hash>", "1",
     "org_type, name_he",
     f"{len(vocab.ORGS)} גופים קנוניים עם שמות חלופיים לזיהוי בטקסט; רשויות מקומיות (LOCAL_AUTHORITY); גופים נוספים שחולצו."),
    ("Community", "◐", "יישוב", "COM-<hash>", "1",
     "name_he",
     "יישוב שהוזכר בממצא. cbs_code של האונטולוגיה עדיין ריק."),
    ("Region", "✚", "אזור", "REG-<hash>", "1",
     "name_he",
     "אזור או קבוצת יישובים (עוטף עזה, קו העימות בצפון, הנגב המערבי). מבחין בין יישוב לאזור."),
    ("PopulationGroup", "◐", "קבוצת אוכלוסייה", "POP-<קוד>", "1",
     "group_type",
     "כאן כסוג קבוצה ארצי, לא כקבוצה ביישוב. נוספו 10 סוגים (מפונים, נפגעי איבה, חטופים, פצועים, מילואימניקים ועוד)."),
    ("Domain", "✚", "תחום", "DOM-<קוד>", "—",
     "code, name_he",
     f"{len(vocab.DOMAINS)} תחומי מדיניות (ביטחון, פינוי, בריאות הנפש, חינוך, כלכלה, אנרגיה, סייבר ועוד)."),
    ("EvacuationPhase", "●", "שלב בפינוי", "PHS-0..6", "1",
     "phase_order", "שלבי הפינוי לפי האונטולוגיה, לממצאים שעוסקים בפינוי."),
    ("LegalBasis", "●", "בסיס נורמטיבי", "LAW-<סוג>-<מספר>", "1",
     "basis_type, reference_number, issued_year", "חוק, החלטת ממשלה או נוהל שהדוח מצטט (CITES)."),
    ("InformationSystem", "●", "מערכת מידע", "SYS-<hash>", "3",
     "name_he", "מערכת מידע שהדוח בחן, עם הבעיה שנמצאה (EXAMINES.issue_he)."),
    ("GovernmentProgram", "✚", "תוכנית ממשלתית", "PRG-<hash>", "3",
     "name_he, budget_nis", "תוכנית או מסגרת ממשלתית: תקומה, מלון אורחים, מרחק בטוח, מענקים."),
]

RELS = [
    ("HAS_CHUNK", "Source", "Chunk", "—", "✚", "הקטעים של המסמך"),
    ("NEXT", "Chunk", "Chunk", "—", "✚", "הקטע הבא באותו מסמך"),
    ("MENTIONS", "Chunk", "Organization, Community, Region", "count", "✚", "אזכור בטקסט (זיהוי לפי שמות חלופיים)"),
    ("EVIDENCED_IN", "Finding, Recommendation, Claim, EarlyWarning", "Chunk", "match_score", "✚", "הקטע שבו מופיע הציטוט. בסיס ל'מוכנות מוכחת'"),
    ("DERIVED_FROM", "Finding, Recommendation, Claim, EarlyWarning", "Source", "locator", "●", "המסמך והעמוד"),
    ("HAS_VERSION", "AfterActionReview", "Source", "—", "✚", "גרסאות הדוח: מלא, תקציר, אנגלית"),
    ("PART_OF", "AfterActionReview", "AfterActionReview", "—", "✚", "פרק שפורסם כקובץ נפרד"),
    ("REVIEWED_BY", "Incident", "AfterActionReview", "—", "●", "הביקורות על האירוע"),
    ("PRODUCES", "AfterActionReview", "Finding, Recommendation, Claim, Lesson", "—", "◐", "הורחב: גם המלצות וטענות"),
    ("DOCUMENTS", "AfterActionReview", "EarlyWarning, Assumption", "—", "✚", "הדוח מתעד התרעה או הנחה"),
    ("AUDITED", "AfterActionReview", "Organization", "—", "✚", "הגופים המבוקרים"),
    ("ISSUED_BY", "Source, EarlyWarning", "Organization", "—", "✚", "מי פרסם"),
    ("IN_DOMAIN", "AfterActionReview, Finding", "Domain", "—", "✚", "תחום המדיניות"),
    ("CONCERNS", "Finding", "Organization", "—", "✚", "הגוף שהממצא עוסק בו או מבקר"),
    ("LOCATED_AT", "Finding", "Community, Region", "—", "✚", "היכן"),
    ("AFFECTS_GROUP", "Finding", "PopulationGroup", "—", "✚", "מי נפגע"),
    ("IN_PHASE", "Finding", "EvacuationPhase", "—", "◐", "הורחב מ-CriticalTask גם לממצא"),
    ("INDICATES_GAP", "Finding", "Gap", "—", "✚", "הממצא מצביע על פער"),
    ("QUANTIFIED_BY", "Finding", "KeyFigure", "—", "✚", "הנתון המספרי"),
    ("ADDRESSES", "Recommendation", "Finding, Gap", "—", "●", "הורחב: גם אל Finding"),
    ("DIRECTED_TO", "Recommendation", "Organization", "—", "✚", "הגוף שההמלצה מופנית אליו"),
    ("ABOUT", "Claim", "Organization", "—", "◐", "הורחב: טענה על גוף"),
    ("PRECEDED", "EarlyWarning", "Incident", "—", "✚", "ההתרעה ניתנה לפני האירוע"),
    ("TESTED", "Incident", "Assumption", "outcome", "◐", "האירוע כמבחן מציאות להנחה (במקום SimulationScenario)"),
    ("LEARNED_FROM", "Lesson", "Finding", "—", "✚", "הממצאים שמהם נלמד הלקח"),
    ("CITES", "AfterActionReview", "LegalBasis", "—", "✚", "הבסיס הנורמטיבי שהדוח מצטט"),
    ("EXAMINES", "AfterActionReview", "InformationSystem, GovernmentProgram", "issue_he", "✚", "מה הדוח בחן"),
    ("OPERATED_BY", "InformationSystem", "Organization", "—", "●", "המפעיל"),
    ("LED_BY", "GovernmentProgram", "Organization", "—", "◐", "הגוף המוביל"),
    ("GOVERNS", "Organization (רשות מקומית)", "Community, Region", "—", "✚", "הרשות והיישוב או האזור שבתחומה"),
]

NEW_FINDING_TYPES = {
    "GAP_NO_PLAN": "אין תוכנית או מדיניות כלל", "GAP_PLAN_OUTDATED": "תוכנית לא עדכנית",
    "GAP_COORDINATION": "כשל תיאום בין גופים", "GAP_INFORMATION_SHARING": "מידע לא הועבר בין גופים",
    "GAP_WORKFORCE": "כוח אדם והכשרה", "GAP_PHYSICAL_PROTECTION": "מיגון ומרחבים מוגנים",
    "GAP_FUNDING_DELAY": "כסף אושר באיחור או לא הועבר", "GAP_OVERSIGHT": "אין בקרה ומעקב",
    "GAP_SERVICE_ACCESS": "אנשים לא קיבלו שירות או זכות", "GAP_INEQUITY": "אי-שוויון בין קבוצות או אזורים",
    "GAP_REGULATION": "כללים ואמות מידה חסרים", "GAP_STRATEGY": "אין תפיסה או אסטרטגיה לאומית",
    "GAP_SUPPLY_CHAIN": "שרשרת אספקה", "OTHER": "אחר",
}
NEW_GROUPS = ["EVACUEES", "VICTIMS_AND_BEREAVED", "HOSTAGES_AND_FAMILIES", "WOUNDED", "RESERVISTS", "STUDENTS",
              "SMALL_BUSINESSES", "BEDOUIN", "RESIDENTS_SOUTH", "RESIDENTS_NORTH"]
REVIEW_TYPES = {"STATE_COMPTROLLER": "מבקר המדינה", "COMMISSION": "ועדת חקירה או בדיקה", "RESEARCH": "מחקר",
                "PARLIAMENT_RESEARCH": "מרכז המחקר והמידע של הכנסת", "GOV_REPORT": "דוח ממשלתי",
                "GOV_DECISION_DRAFT": "הצעת החלטה"}
VERSION_KINDS = {"REPORT": "דוח", "ABSTRACT": "תקציר", "ABSTRACT_EN": "תקציר באנגלית",
                 "FULL_BOOK": "דוח מלא (ספר)", "ABSTRACT_BOOK": "ספר תקצירים"}


def e(s):
    return html.escape(str(s))


def table(head, rows):
    out = ["<table><tr>" + "".join(f"<th>{e(h)}</th>" for h in head) + "</tr>"]
    for r in rows:
        out.append("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>")
    return "\n".join(out) + "</table>"


def main():
    kg = json.loads((ROOT / "graph" / "data" / "kg.json").read_text(encoding="utf-8"))
    meta = json.loads(((ROOT / "site" / "data") if (ROOT / "site" / "data").exists() else (ROOT / "data")) .joinpath("meta.json").read_text(encoding="utf-8"))
    nc = Counter(n["label"] for n in kg["nodes"])
    nc["Chunk"] = meta["chunks"]
    rc = Counter(r["type"] for r in kg["rels"])
    rc["HAS_CHUNK"] = meta["chunks"]
    rc["NEXT"] = meta["chunks"] - meta["docs"]
    fnd = [n for n in kg["nodes"] if n["label"] == "Finding"]
    anchored = sum(1 for r in kg["rels"] if r["type"] == "EVIDENCED_IN")
    units = sum(1 for n in kg["nodes"] if n["label"] == "AfterActionReview" and n.get("description"))
    sev = Counter(f.get("severity") for f in fnd)
    ftype = Counter(f.get("finding_type") for f in fnd).most_common(15)
    orgs = Counter(r["to"] for r in kg["rels"] if r["type"] == "CONCERNS")
    name = {n["node_id"]: n.get("name_he") for n in kg["nodes"]}

    H = []
    H.append(f"""<h1>אונטולוגיה לאסון 7 באוקטובר – גרף ידע ו-GraphRAG</h1>
<p>הרחבה של <a href="{SRC_DOC}">האונטולוגיה האידיאלית לתכנון פינוי יישובים בחירום – MRFPS</a> לגרף ידע על אסון 7 באוקטובר 2023 ומלחמת חרבות ברזל. דצמבר 2026.</p>
<h2>מטרה, מקורות ועקרונות</h2>
<p>הגרף מחבר בין שלוש שכבות: <b>הטקסט</b> (174 מסמכים, {meta['chunks']:,} קטעים עם וקטורים), <b>הביקורת</b> (ממצאים, המלצות, התרעות, הנחות ולקחים שחולצו מהדוחות) ו<b>העולם</b> (גופים, יישובים, אזורים, קבוצות אוכלוסייה, תחומים, תוכניות ובסיסים נורמטיביים). כך אפשר לשאול שאלות בשפה חופשית (RAG), ולקבל לצד הקטעים גם את הממצאים, הגופים וההמלצות שקשורים אליהם (GraphRAG).</p>
<p><b>מקורות:</b> דוחות מבקר המדינה על מתקפת 7 באוקטובר ומלחמת חרבות ברזל (2025–2026: 162 קבצים, תקצירים ודוחות מלאים), ומסמכים ומחקרים נוספים (12): דוח ועדת החקירה האזרחית, בנק ישראל, מכון מאיירס-ג'וינט-ברוקדייל, מרכז המחקר והמידע של הכנסת, מנהלת תקומה ומשרד ראש הממשלה. הטקסט הופק ב-OCR מקובצי ה-PDF.</p>
<p><b>עקרונות MRFPS שנשמרו:</b></p>
<ol>
<li><b>מוכנות מוכחת, לא מוצהרת.</b> כל ממצא, המלצה, טענה והתרעה מעוגנים לעמוד במסמך (DERIVED_FROM) ולקטע שבו מופיע הציטוט (EVIDENCED_IN), עם ציון התאמה.</li>
<li><b>הבינה המלאכותית ממליצה, האדם מחליט.</b> כל צומת שחולץ מסומן created_by_type = AI_PROPOSED ו-status = AI_ANALYZED, עד בדיקת אדם. לקחים נשארים ברמת למידה 1 (זוהה).</li>
<li><b>לא ממציאים ערכים.</b> נתונים מספריים נשמרים כפי שנכתבו בדוח (KeyFigure). כשה-OCR שיבש מספר, הדבר מצוין בשם הנתון.</li>
<li><b>שום דבר לא נמחק.</b> הטעינה מבוססת MERGE, וכל הצמתים מסומנים kg = 'oct7', כך שהגרף יכול לשבת באותו מסד נתונים עם גרף הפיילוט.</li>
</ol>
<p><b>סימון:</b> ● ישות או קשר של MRFPS בשימוש כפי שהם · ◐ ישות של MRFPS עם שדות או שימוש חדשים · ✚ חדש באונטולוגיה הזו.</p>
<h2>תמונת על</h2>
{table(["שכבה", "שאלה", "ישויות"], [
        ["טקסט", "איפה זה כתוב?", "Source, Chunk"],
        ["ביקורת", "מה נמצא, מה הומלץ, מה הוזהר מראש?", "AfterActionReview, Finding, Gap, Recommendation, Claim, EarlyWarning, Assumption, Lesson, KeyFigure"],
        ["עולם", "על מי, איפה, באיזה תחום ועל סמך מה?", "Organization, Community, Region, PopulationGroup, Domain, EvacuationPhase, LegalBasis, InformationSystem, GovernmentProgram, Incident"],
    ])}
<p>היקף הגרף כרגע: {sum(nc.values()):,} צמתים ו-{sum(rc.values()):,} קשרים. {units} דוחות ומסמכים עברו חילוץ, ונמצאו בהם {len(fnd):,} ממצאים. {anchored:,} פריטים עוגנו לקטע המקור.</p>
<h2>מילון הישויות</h2>
<p>שדות השלד של MRFPS חלים על כל צומת: node_id, name_he, description, status, version, epistemic_class, confidence, created_by_type. נוסף שדה kg = 'oct7'. בטבלה מופיעים השדות הייחודיים בלבד.</p>
""")
    H.append(table(["ישות", "", "שם", "מזהה", "שכבת MRFPS", "שדות", "משמעות", "צמתים"],
                   [[f"<b>{e(a)}</b>", b, e(c), e(d), e(l), e(f), e(m), f"{nc.get(a, 0):,}"] for a, b, c, d, l, f, m in ENTITIES]))
    H.append("<h2>קשרים</h2>")
    H.append(table(["קשר", "מ-", "אל", "מאפיינים", "", "משמעות", "מופעים"],
                   [[f"<b>{e(t)}</b>", e(a), e(b), e(p), s, e(m), f"{rc.get(t, 0):,}"] for t, a, b, p, s, m in RELS]))
    H.append("<h2>מילוני ערכים</h2><h3>finding_type – ערכים חדשים</h3>"
             "<p>כל 23 הערכים של MRFPS נשמרים. נוספו ערכים לתחומים שמעבר לפינוי:</p>")
    H.append(table(["קוד", "משמעות"], [[e(k), e(v)] for k, v in NEW_FINDING_TYPES.items()]))
    H.append("<h3>PopulationGroup.group_type – ערכים חדשים</h3>")
    H.append(table(["קוד", "תווית"], [[e(k), e(vocab.GROUPS[k])] for k in NEW_GROUPS]))
    H.append("<h3>Domain – תחומים</h3>")
    H.append(table(["קוד", "תחום"], [[e(k), e(v)] for k, v in vocab.DOMAINS.items()]))
    H.append("<h3>AfterActionReview.review_type – ערכים חדשים</h3>")
    H.append(table(["קוד", "סוג"], [[e(k), e(v)] for k, v in REVIEW_TYPES.items()]))
    H.append("<h3>Source.version_kind</h3>")
    H.append(table(["קוד", "גרסה"], [[e(k), e(v)] for k, v in VERSION_KINDS.items()]))
    H.append("<h3>Organization – גופים קנוניים</h3>")
    H.append(table(["קוד", "גוף", "org_type", "שמות לזיהוי בטקסט"],
                   [[e(k), e(n), e(t), e(" · ".join(a))] for k, (n, t, a) in vocab.ORGS.items()]))
    H.append(f"""<h2>תמונת הממצאים</h2>
<p>חומרה: {' · '.join(f'{k}: {v}' for k, v in sev.most_common())}.</p>""")
    H.append(table(["סוג ממצא", "ממצאים"], [[e(k), v] for k, v in ftype]))
    H.append("<h3>הגופים שהממצאים עוסקים בהם הכי הרבה</h3>")
    H.append(table(["גוף", "ממצאים"], [[e(name.get(k, k)), v] for k, v in orgs.most_common(15)]))
    H.append("""<h2>תהליך הבנייה</h2>
<ol>
<li><b>קטעים ווקטורים</b> (build/build_index.py): פיצול כל עמוד לחלונות של 140 מילים, סינון עמודים בלי טקסט קריא, וקטורים של multilingual-e5-small ואינדקס BM25. זה גם הבסיס לאתר החיפוש.</li>
<li><b>חילוץ</b> (graph/EXTRACTION_GUIDE.md): מודל שפה קורא את התקציר העברי של כל דוח (או את המסמך עצמו) ומחלץ JSON לפי סכמה קבועה ומילוני הערכים שלמעלה, עם עמוד וציטוט קצר לכל פריט.</li>
<li><b>בניית הגרף</b> (graph/build_graph.py): המרת החילוץ לצמתים ולקשרים, נרמול גופים לקודים, עיגון כל פריט לקטע לפי עמוד וציטוט, וזיהוי אזכורים של גופים ויישובים בכל הקטעים.</li>
<li><b>טעינה ל-Neo4j</b> (graph/load_neo4j.py): סכמה (graph/cypher/00_schema.cypher, כולל אינדקס וקטורי ואינדקס טקסט מלא), צמתים, קטעים עם וקטורים וקשרים. graph/cypher/10_knowledge_graph.cypher הוא אותו גרף בלי הקטעים, כ-Cypher רגיל.</li>
<li><b>שאילתות</b> (graph/graphrag_query.py, graph/cypher/20_example_queries.cypher): שליפה היברידית של קטעים, הרחבה בגרף לממצאים, להמלצות ולגופים, ותשובה מנומקת עם מקורות.</li>
</ol>
<h2>מגבלות ובקרת איכות</h2>
<ul>
<li><b>OCR:</b> שערים, טבלאות וגרפים בעברית שובשו. מספרים עלולים להיות שגויים, ויש לבדוק אותם מול ה-PDF (הקישור נמצא ב-Source.locator).</li>
<li><b>חילוץ אוטומטי:</b> הממצאים נוסחו מחדש בקצרה בידי מודל שפה. הם טיוטה לבדיקה, לא ציטוט. השדה quote מאפשר לאתר את המקור.</li>
<li><b>יישוב או אזור:</b> הסיווג בין Community ל-Region נעשה לפי מילות מפתח בשם, ויש לבדוק אותו.</li>
<li><b>גופים:</b> גופים מחוץ לרשימה הקנונית נשמרו כ-ORG-X, ורשויות מקומיות כ-ORG-LA. איחוד כפילויות ביניהם הוא שלב בדיקה הבא.</li>
<li><b>אזכורים:</b> זוהו לפי שמות חלופיים. "הממשלה" ו"מבקר המדינה" לא נספרו, כי הם מופיעים כמעט בכל עמוד.</li>
<li><b>הצעד הבא לפי MRFPS:</b> בדיקת אדם של הממצאים (מ-AI_ANALYZED ל-APPROVED), קישור ממצאים חוזרים בין דוחות (REPEATS), וחיבור ל-Mission, CriticalTask ו-ReadinessRequirement של גרף הפיילוט.</li>
</ul>""")
    css = ("body{font-family:Arial;direction:rtl}table{border-collapse:collapse;margin:8px 0}"
           "td,th{border:1px solid #bbb;padding:4px 6px;vertical-align:top;font-size:10pt}th{background:#eef2f7}")
    doc = f'<!DOCTYPE html><html lang="he" dir="rtl"><head><meta charset="utf-8"><title>אונטולוגיה לאסון 7 באוקטובר</title><style>{css}</style></head><body>{"".join(H)}</body></html>'
    out = ROOT / "graph" / "ONTOLOGY_OCT7.html"
    out.write_text(doc, encoding="utf-8")
    print(out, len(doc))


if __name__ == "__main__":
    main()
