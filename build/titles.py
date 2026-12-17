"""Adds Hebrew display titles ("h") to site/data/docs.json.

The State Comptroller files have English slugs; titles per report set were
written from each set's opening pages (English abstract or Hebrew cover).
Rerun after build_index.py.
"""
import json
import re
from pathlib import Path

SETS = {
    "2025-102025.10-101-Mazon": "הבטחת צורכי המזון של מדינת ישראל בחירום",
    "2025.10-101-Mazon": "הבטחת צורכי המזון של מדינת ישראל בחירום",
    "2025-Agriculture": "ענף החקלאות במלחמת חרבות ברזל",
    "2025-Effective": "אפקטיביות מכשול קו התפר והמעברים בגזרת עוטף ירושלים",
    "2025-Eilat": "קידום התיירות והפיתוח הכלכלי של העיר אילת בצל המלחמה",
    "2025-Financial-and-Budgetary-101": "הקבינט החברתי־כלכלי במהלך המלחמה ובתקופה שקדמה לה",
    "2025-Financial-and-Budgetary-102": "ניהול כלכלי ותקציבי והיערכות למלחמה בשנים 2023–2024",
    "2025-Financial-and-Budgetary-102-A": "ההיערכות הכלכלית לשעת חירום לפני המלחמה",
    "2025-Financial-and-Budgetary-102-B": "הכנת תקציבי המלחמה בשנים 2023–2024 במשרד האוצר",
    "2025-Financial-and-Budgetary-102-C": "ביצוע תקציב המלחמה בתחילת מלחמת חרבות ברזל",
    "2025-Government-Management": "ניהול המדינה בשעת חירום – ספר דוחות",
    "2025-Reservists-101-Benefit": "תגמול משרתי המילואים והגנה על זכויותיהם בעבודה",
    "2025-Reservists-102-Higher-Education": "סיוע מערכת ההשכלה הגבוהה לסטודנטים משרתי מילואים",
    "2025-Security-Conception": "היעדר תפיסת ביטחון לאומי והשפעתו על הדרג המדיני ועל צה״ל",
    "2025-Security-Conception-FULL-Report": "היעדר תפיסת ביטחון לאומי והשפעתו על הדרג המדיני ועל צה״ל",
    "2025-Shilton-101-Special": "שלטון מקומי בחירום: טיפול באוכלוסיות מיוחדות ברשויות שלא פונו",
    "2025-Shilton-102-Psy-Edu": "שלטון מקומי בחירום: השירות הפסיכולוגי החינוכי והמענה הרגשי",
    "2025-Shilton-103-Manpower": "שלטון מקומי בחירום: כוח אדם ברשויות המקומיות",
    "2025-Shilton-104-Response": "שלטון מקומי בחירום: מענה לפניות ולתלונות הציבור",
    "2025-Shilton-104-Response-NAGISH": "שלטון מקומי בחירום: מענה לפניות ולתלונות הציבור",
    "2025-Swords-of-Iron-100": "טיפול בבריאות הנפש בעקבות 7 באוקטובר והמלחמה",
    "2025-Swords-of-Iron-200": "הפעלת מרכזי החוסן ביישובי קו העימות",
    "2025-Swords-of-Iron-300": "הסדרת הסיוע לנפגעי מתקפת 7 באוקטובר",
    "2025-Swords-of-Iron-400": "צוותי החירום היישוביים (צח״י) לפני המלחמה ובפרוצה",
    "2025.12-76B-103-Ramon": "נמל התעופה רמון: הגנה מפני איומים ביטחוניים",
    "2025.12-76B-105-Hagana": "הגנה על מתקנים חיוניים מפני טילים, רקטות ואיומים אוויריים – מעקב",
    "2025.6-North": "המענה הממשלתי לצורכי יישובי הצפון במלחמה – החזית האזרחית־כלכלית",
    "2025.6-Small-Businesses": "סיוע כלכלי לעסקים קטנים בחודשים הראשונים של המלחמה",
    "2026-05-101-Blood": "משק הדם הלאומי בשגרה ובחירום, בדגש על 7 באוקטובר",
    "2026-05-102-Security-Coordinators": "רבש״צים וכיתות הכוננות",
    "2026-05-103-Production-in-Israel": "ייצור אמצעי לחימה בישראל (״כחול־לבן״) במלחמה",
    "2026-05-104-Hospitals": "פערי המיגון בבתי חולים – דוח משלים",
    "2026-06-Cyber-101": "היערכות המדינה לאיומי סייבר ותפקודה במלחמה",
    "2026-Emergency-101-Tax": "היערכות רשות המסים לפיצוי על נזקי מלחמה",
    "2026-Emergency-102-Education": "היערכות מערכת החינוך ללמידה בחירום ותפקודה במלחמה",
    "2026-Emergency-103-Hospitals": "מיגון בתי חולים",
    "2026-Emergency-104-Local": "התגוננות ומקלטים ברשויות המקומיות",
    "2026-Evacuation-101": "פינוי אוכלוסייה: קליטת המפונים והטיפול בהם בגופי הממשלה",
    "2026-Evacuation-201": "פינוי אוכלוסייה, פרק 1: מהלך האירועים, נורמות וגופים מבוקרים",
    "2026-Evacuation-202": "פינוי אוכלוסייה, פרק 2: היערכות הרשויות המקומיות בדרום לפינוי",
    "2026-Evacuation-203": "פינוי אוכלוסייה, פרק 3: היערכות הרשויות המקומיות בצפון לפינוי",
    "2026-Evacuation-204": "פינוי אוכלוסייה, פרק 4: היערכות רשויות מקומיות לקליטת מפונים",
    "2026-Evacuation-205": "פינוי אוכלוסייה, פרק 5: פינוי רשויות מקומיות בדרום והקשר עם התושבים",
    "2026-Evacuation-206": "פינוי אוכלוסייה, פרק 6: פינוי רשויות מקומיות בצפון והקשר עם התושבים",
    "2026-Evacuation-207": "פינוי אוכלוסייה, פרק 7: קליטת המפונים ברשויות המקומיות",
    "2026-Evacuation-208": "פינוי אוכלוסייה, פרק 8: שירותים למפונים – צרכים מיידיים ובסיסיים",
    "2026-Evacuation-209": "פינוי אוכלוסייה, פרק 9: שירותי חינוך למפונים",
    "2026-Evacuation-210": "פינוי אוכלוסייה, פרק 10: שירותי רווחה למפונים",
    "2026-Evacuation-211": "פינוי אוכלוסייה, פרק 11: רשויות מקומיות בחודשי המלחמה הראשונים",
    "2026-Evacuation-301": "פינוי אוכלוסייה: ניהול המידע על הטיפול במפונים",
    "2026-Evacuation-All-Abstracts": "פינוי אוכלוסייה וקליטתה – ספר התקצירים",
    "2026-Gov-Structure": "מבנה הממשלה בישראל: שינויים והשלכותיהם על תפקודה",
    "2026-Infrastructure-101": "היערכות משק האנרגיה לחירום: דלקים, גפ״מ וגז טבעי",
    "2026-Infrastructure-102": "היערכות משק החשמל למלחמה ופעולותיו במהלכה",
    "2026-Infrastructure-PartB-Aviation": "רציפות שירותי התעופה בחירום",
    "2026-Infrastructure-PartB-Non-Israeli-Workers": "העסקת עובדים לא ישראלים לפני המלחמה ובמהלכה",
    "2026-Negev": "שיקום ופיתוח יישובי הנגב המערבי וקהילותיהם",
    "2026-Negev-ALL-Report": "שיקום ופיתוח יישובי הנגב המערבי וקהילותיהם",
    "2026-Security-Prisoners": "ניהול אסירים ביטחוניים ושחרורם",
    "2026-Swords-of-Iron-101": "פינוי פצועים לבתי החולים במתקפת 7 באוקטובר",
    "2026-Swords-of-Iron-102": "השיקום הרפואי של פצועי המלחמה",
    "2026-Swords-of-Iron-103": "התיאום בין הממשלה לבין החברה האזרחית וההתנדבות במלחמה",
    "2026-Swords-of-Iron-104": "מיגון מוסדות ציבור מפני טילים ורקטות",
    "Haravot-Barzel-Abstracts-01": "ספר התקצירים 1: ניהול המדינה בשעת חירום",
    "Haravot-Barzel-Abstracts-02": "ספר התקצירים 2: ביטחון המדינה",
    "Haravot-Barzel-Abstracts-03": "ספר התקצירים 3: אוכלוסייה ונפגעים",
    "Haravot-Barzel-Abstracts-04": "ספר התקצירים 4: פינוי אוכלוסייה וקליטתה",
    "Haravot-Barzel-Abstracts-05": "ספר התקצירים 5: העורף",
}
OTHER = {"fullreportread": "ועדת החקירה האזרחית לאסון 7 באוקטובר – דין וחשבון"}


def label(name):
    if re.search(r"-NAGISH", name):
        return " (תקציר, גרסה נגישה" + (", באנגלית)" if name.endswith("EN") else ")")
    if re.search(r"Taktzir-EN|Taktzir.*-EN$", name):
        return " (תקציר באנגלית)"
    if "Taktzir" in name:
        return " (תקציר)"
    if name.endswith("-EN"):
        return " (באנגלית)"
    if re.search(r"ALL-REPORT|All-Report|FULL-Report|-Book$", name, re.I):
        return " (דוח מלא)"
    return ""


def base(name):
    for k in sorted(SETS, key=len, reverse=True):
        if name == k or name.startswith(k + "-"):
            return k
    return None


def main():
    p = Path(__file__).resolve().parent.parent / "site" / "data" / "docs.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    missing = []
    for d in data["docs"]:
        if d["g"] == 1:
            d["h"] = OTHER.get(d["t"], d["t"])
            continue
        k = base(d["t"])
        if not k:
            missing.append(d["t"])
            d["h"] = d["t"]
        else:
            d["h"] = SETS[k] + label(d["t"])
    p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    print("missing:", missing)
    for d in data["docs"][:12]:
        print(d["t"], "→", d["h"])


if __name__ == "__main__":
    main()
