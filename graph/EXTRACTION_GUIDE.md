# Extraction guide: 7 October knowledge graph

You extract a knowledge graph from one OCR'd document at a time. The documents are State Comptroller reports on the 7 October 2023 attack and the Swords of Iron war (mostly the Hebrew abstract, "תקציר"), plus a few Knesset, Bank of Israel, Brookdale, Tkuma Directorate and commission documents.

The text is OCR output: cover pages and graphics produce garbage lines; ignore them. Page markers look like `===== עמוד N =====`; N is the page number to cite.

## Rules

1. **Only what the document says.** Do not add facts from your own knowledge. If a field is unknown, use `null` (or `[]`).
2. **Hebrew text fields in Hebrew**, short and factual, written in your own words (one sentence, at most ~40 words), except `quote`.
3. **`quote`**: 6–20 consecutive words copied exactly from the cited page (OCR errors included), so the statement can be anchored to the passage. No quote longer than 20 words.
4. **`page`**: the number from the nearest preceding `===== עמוד N =====` marker.
5. **Organizations**: use the codes in the table below. If a body is not listed, write `NEW:<Hebrew name>` (e.g. `NEW:רשות מקרקעי ישראל`). Local authorities: `LA:<Hebrew name>` (e.g. `LA:שדרות`, `LA:מועצה אזורית שער הנגב`).
6. **Places** (`places`): Hebrew names of communities, cities, regions as written (normalize obvious OCR errors only when certain), e.g. `בארי`, `קריית שמונה`, `עוטף עזה`, `יישובי קו העימות בצפון`.
7. Coverage: aim for **all main findings** (typically 8–30 per report) and **all main recommendations**. Prefer the report's own "findings" and "recommendations" sections. Include key quantities in `figures`.
8. Write **valid JSON** (UTF-8, no comments, no trailing commas) with the Write tool to the output path you were given. One file per unit.

## Output schema

```json
{
  "unit": "<unit id as given>",
  "review": {
    "review_type": "STATE_COMPTROLLER | COMMISSION | RESEARCH | PARLIAMENT_RESEARCH | GOV_REPORT | GOV_DECISION_DRAFT",
    "issuer": "ORG-...",
    "published_at": "YYYY-MM or YYYY-MM-DD or null",
    "audit_period": "e.g. 10.2023–06.2024, or null",
    "summary_he": "2–3 sentences: what was examined and the bottom line",
    "domains": ["DOMAIN codes"],
    "audited_orgs": ["ORG-...", "LA:..."]
  },
  "findings": [{
    "key": "F1",
    "statement_he": "...",
    "finding_type": "FINDING_TYPE code",
    "severity": "CRITICAL | HIGH | MEDIUM | LOW",
    "layer": 1,
    "gap_type": "GAP_TYPE code or null",
    "phase": "PHS-0..PHS-6 or null (evacuation-related findings only)",
    "orgs": ["ORG-... responsible or criticized"],
    "places": ["..."],
    "population_groups": ["GROUP codes"],
    "domains": ["DOMAIN codes"],
    "figures": [{"value": 1234, "unit": "UNIT code", "measure_he": "what is counted", "as_of": "date or null"}],
    "repeat_of": "earlier audit/report the finding repeats, e.g. 'דוח מבקר המדינה 2007', or null",
    "page": 12,
    "quote": "..."
  }],
  "recommendations": [{
    "key": "R1",
    "action_he": "...",
    "directed_to": ["ORG-..."],
    "addresses": ["F1", "F3"],
    "intervention_type": ["PREVENT | DETECT | MITIGATE | BLOCK | SUBSTITUTE | BACKUP | ESCALATE | RECOVER"],
    "urgency": "HIGH | MEDIUM | LOW | null",
    "page": 30,
    "quote": "..."
  }],
  "positive_aspects": [{"statement_he": "...", "orgs": ["ORG-..."], "page": 9, "quote": "..."}],
  "prior_warnings": [{"key": "W1", "statement_he": "warning/recommendation issued before 7.10.23", "year": 2020, "by": "ORG-... or text", "acted_upon": "YES | PARTIAL | NO | UNKNOWN", "page": 5, "quote": "..."}],
  "assumptions": [{"key": "A1", "statement_he": "planning assumption", "status": "REFUTED | CONFIRMED | OPEN", "criticality": "CRITICAL | HIGH | MEDIUM | LOW", "page": 7}],
  "legal_bases": [{"ref_he": "החלטת ממשלה 4877", "basis_type": "PRIMARY_LAW | REGULATION | GOV_DECISION | TEMPORARY_ORDER | PROCEDURE | DIRECTIVE", "year": 2019, "page": 3}],
  "systems": [{"name_he": "information system name", "operated_by": "ORG-...", "issue_he": "problem found or null", "page": 14}],
  "programs": [{"name_he": "government program / plan name (e.g. 'מלון אורחים', 'תקומה')", "owner": "ORG-...", "budget_nis": 1000000 , "page": 8}],
  "lessons": [{"key": "L1", "statement_he": "general lesson implied by the findings", "from": ["F1"]}]
}
```

`layer` = the MRFPS layer the finding is about: 1 mission/ownership/scope · 2 required readiness/standards · 3 actual state/assets/systems · 4 evidence/data/exercises · 5 gaps/assessment · 6 risk/early warning · 7 scenarios/assumptions · 8 decisions/actions · 9 verification/learning.

## Controlled vocabularies

**FINDING_TYPE**: MISSING_SINGLE_OWNER · NOT_EXECUTABLE_PAPER_PLAN · MISSING_CRITICAL_TASKS · SCOPE_BLIND_SPOT · INTERMINISTERIAL_DRAFT_ONLY · MISSING_POPULATION_REGISTRY · EXTRATERRITORIAL_AUTHORITY_GAP · AMBIGUITY · UNMEASURABLE_CRITERION · MISSING_CAPABILITY_OR_REQUIREMENT · GAP_SCENARIO_NOT_COVERED · GAP_RECEPTION_CAPACITY · GAP_COMMUNITY_UNASSIGNED · GAP_TRANSPORT_UNCONTRACTED · GAP_REGISTRY_FRAGMENTED · GAP_BUDGET_SOURCE_MISSING · GAP_LEGAL_BASIS_WEAK · GAP_SERVICE_CONTINUITY · GAP_NOT_EXERCISED · GAP_RETURN_CRITERIA_MISSING · GAP_DECISION_LATENCY · GAP_REPEAT_FINDING · and new for 7 October: GAP_NO_PLAN (no plan/policy at all) · GAP_PLAN_OUTDATED · GAP_COORDINATION (between bodies) · GAP_INFORMATION_SHARING · GAP_WORKFORCE (staffing, training) · GAP_PHYSICAL_PROTECTION (shelters, מיגון) · GAP_FUNDING_DELAY (money approved late / not transferred) · GAP_OVERSIGHT (no monitoring/control) · GAP_SERVICE_ACCESS (people did not get a service/benefit) · GAP_INEQUITY (unequal treatment between groups/areas) · GAP_REGULATION (rules/criteria missing or unclear) · GAP_STRATEGY (no national concept/strategy) · GAP_SUPPLY_CHAIN · OTHER.

**PHASE** (evacuation only): PHS-0 היערכות (plan, agreements, registry, drills) · PHS-1 התרעה והחלטה · PHS-2 יציאה ושינוע · PHS-3 קליטה ושיבוץ · PHS-4 שהייה ממושכת (education, welfare, health, temporary housing) · PHS-5 חזרה הביתה · PHS-6 שיקום.

**Inconsistent OCR numbers**: if the same figure appears with different values on different pages, record the value the text states most clearly (or the percentage), and add "(OCR לא ודאי)" to `measure_he`.

**Large documents** (over ~150 KB): read the table of contents, the executive summary / findings / recommendations chapters and the conclusions; you need not read every page. Stop reading after ~250 KB.

**GAP_TYPE**: MISSING · STALE · CONDITION_MISMATCH · PARTIAL · CONTRADICTORY · SPOF · CAPACITY_SHORTFALL.

**GROUP**: GENERAL · ELDERLY · DISABILITY · MEDICAL_DEPENDENT · CHILDREN · YOUTH_AT_RISK · WELFARE_KNOWN · UNPROTECTED_HOUSING · SELF_EVACUEES · STAYERS · FARMERS_AND_LIVESTOCK · FOREIGN_WORKERS · and new: EVACUEES · VICTIMS_AND_BEREAVED (נפגעי איבה ומשפחות שכולות) · HOSTAGES_AND_FAMILIES · WOUNDED · RESERVISTS · STUDENTS · SMALL_BUSINESSES · BEDOUIN · RESIDENTS_SOUTH · RESIDENTS_NORTH.

**DOMAIN**: SECURITY · NATIONAL_STRATEGY · EMERGENCY_MANAGEMENT · EVACUATION · LOCAL_GOVERNMENT · HEALTH · MENTAL_HEALTH · EDUCATION · HIGHER_EDUCATION · WELFARE · ECONOMY_BUDGET · BUSINESS_EMPLOYMENT · AGRICULTURE · FOOD_SECURITY · ENERGY · INFRASTRUCTURE · AVIATION · CYBER · CIVIL_PROTECTION · REHABILITATION · VICTIMS_COMPENSATION · RESERVISTS · GOVERNANCE · CIVIL_SOCIETY · TOURISM · PRISONERS · DEFENSE_INDUSTRY · INFORMATION_SYSTEMS.

**UNIT**: PERSONS · HOURS · DAYS · KM · PERCENT · NIS · SEATS · BEDS · COUNT · MONTHS · YEARS.

## Organizations (codes)

| Code | Body |
|---|---|
| ORG-GOV | הממשלה |
| ORG-CABINET | הקבינט המדיני-ביטחוני |
| ORG-SECOCAB | הקבינט החברתי-כלכלי |
| ORG-PMO | משרד ראש הממשלה |
| ORG-NSC | המטה לביטחון לאומי (מל"ל) |
| ORG-MOF | משרד האוצר (כולל אגף התקציבים, החשב הכללי) |
| ORG-TAX | רשות המסים (כולל קרן הפיצויים) |
| ORG-MOD | משרד הביטחון |
| ORG-IDF | צה"ל (כולל אגפים ופיקודים, למעט פיקוד העורף) |
| ORG-HFC | פיקוד העורף |
| ORG-NEMA | רשות החירום הלאומית (רח"ל) |
| ORG-PASACH | מערך פס"ח / ועדת פס"ח |
| ORG-MOIN | משרד הפנים |
| ORG-MOH | משרד הבריאות |
| ORG-MDA | מגן דוד אדום |
| ORG-HMO | קופות החולים |
| ORG-MOE | משרד החינוך |
| ORG-CHE | המועצה להשכלה גבוהה / ות"ת |
| ORG-MOW | משרד הרווחה והביטחון החברתי |
| ORG-NII | המוסד לביטוח לאומי |
| ORG-MOEC | משרד הכלכלה והתעשייה |
| ORG-SBA | הסוכנות לעסקים קטנים ובינוניים |
| ORG-MOAG | משרד החקלאות |
| ORG-MOEN | משרד האנרגיה והתשתיות |
| ORG-IEC | חברת החשמל |
| ORG-MOT | משרד התחבורה |
| ORG-CAA | רשות התעופה האזרחית / רשות שדות התעופה |
| ORG-MOTOUR | משרד התיירות |
| ORG-MONEGEV | המשרד לפיתוח הפריפריה, הנגב והגליל |
| ORG-TKUMA | מנהלת תקומה |
| ORG-MOHOUSE | משרד הבינוי והשיכון |
| ORG-MOJ | משרד המשפטים |
| ORG-POLICE | משטרת ישראל |
| ORG-IPS | שירות בתי הסוהר |
| ORG-FIRE | הרשות הארצית לכבאות והצלה |
| ORG-INCD | מערך הסייבר הלאומי |
| ORG-POPAUTH | רשות האוכלוסין וההגירה |
| ORG-CBS | הלשכה המרכזית לסטטיסטיקה |
| ORG-BOI | בנק ישראל |
| ORG-KNESSET | הכנסת / מרכז המחקר והמידע של הכנסת |
| ORG-SCO | משרד מבקר המדינה |
| ORG-CSC | נציבות שירות המדינה |
| ORG-ULG | מרכז השלטון המקומי / מרכז המועצות האזוריות |
| ORG-JDC | ג'וינט / מאיירס-ג'וינט-ברוקדייל |
| ORG-NGO | ארגוני חברה אזרחית ומתנדבים (כללי) |
| ORG-RESILIENCE | מרכזי החוסן |
| ORG-CIVCOM | ועדת החקירה האזרחית |
| ORG-COMMUNITY_TEAMS | צוותי חירום יישוביים (צח"י) וכיתות כוננות |
