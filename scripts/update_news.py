import datetime
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

FEEDS = [
    ("EASA / EU", "https://www.easa.europa.eu/en/newsroom-and-events/news/rss.xml"),
    ("DroneDJ", "https://dronedj.com/feed/"),
    ("sUAS News", "https://www.suasnews.com/feed/"),
]

FALLBACK_NEWS = [
    {
        "id": 1,
        "cat": "Szigorítás",
        "source": "EASA / HU",
        "age": "Ma",
        "title": "Remote ID és azonosító-ellenőrzés szigorúbb fókuszban",
        "summary": "A kamerás és 250 g feletti gépeknél a kihelyezett azonosító mellett a bekapcsolt Remote ID-t és a friss firmware-t is kérik ellenőrizni.",
    },
    {
        "id": 2,
        "cat": "Légtér",
        "source": "Magyarország",
        "age": "Ma",
        "title": "Eseti légtér és lakott területi korlátozások",
        "summary": "A zöld térképes zóna nem váltja ki a helyi eseti légtér-igénylést; indulás előtt mindig ellenőrizd a hivatalos tájékoztatót.",
    },
    {
        "id": 3,
        "cat": "Jogszabály",
        "source": "Open A1/A3",
        "age": "Ma",
        "title": "Vizsga nélkül tilos a 250 g feletti drónok kültéri használata",
        "summary": "Már a könnyebb középkategóriás gépeknél is kötelező az online elméleti vizsga megléte.",
    },
    {
        "id": 4,
        "cat": "Újdonság",
        "source": "DJI / Hardver",
        "age": "Ma",
        "title": "Hideg időjárási akku-előmelegítés és RTH-küszöb",
        "summary": "5 °C alatt gyorsabb feszültségesés várható, ezért a Return-to-Home magasságot mindig a legmagasabb akadály fölé állítsd.",
    },
]


def clean_text(raw: str) -> str:
    text = re.sub(r"<[^>]+>", " ", raw or "")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def guess_category(title: str, summary: str) -> str:
    blob = f"{title} {summary}".lower()
    if any(k in blob for k in ["ban", "restrict", "fine", "penalty", "remote id", "szigor", "tilt"]):
        return "Szigorítás"
    if any(k in blob for k in ["airspace", "no-fly", "airport", "ctr", "légtér", "eseti"]):
        return "Légtér"
    if any(k in blob for k in ["law", "regulation", "easa", "rule", "jogszabály", "vizsga"]):
        return "Jogszabály"
    return "Újdonság"


def fetch_feed_items(source_name: str, url: str) -> list[dict]:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (AeroSpot-Daily-Updater)"},
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        xml_bytes = resp.read()

    root = ET.fromstring(xml_bytes)
    items = []

    for elem in root.findall(".//item"):
        title = clean_text(elem.findtext("title") or "")
        desc = clean_text(elem.findtext("description") or "")
        if not title:
            continue
        summary = desc[:240] + ("..." if len(desc) > 240 else "")
        items.append(
            {
                "cat": guess_category(title, summary),
                "source": source_name,
                "age": "Ma",
                "title": title,
                "summary": summary or "Friss drónos bejegyzés a forrásból.",
            }
        )

    return items


def main() -> None:
    collected: list[dict] = []
    seen_titles: set[str] = set()

    for source_name, url in FEEDS:
        try:
            feed_items = fetch_feed_items(source_name, url)
            for item in feed_items[:12]:
                key = item["title"].lower()
                if key not in seen_titles:
                    seen_titles.add(key)
                    collected.append(item)
        except Exception as exc:
            print(f"Figyelmeztetés: {source_name} nem érhető el ({exc})")

    for item in FALLBACK_NEWS:
        key = item["title"].lower()
        if key not in seen_titles and len(collected) < 36:
            seen_titles.add(key)
            collected.append(dict(item))

    final_items = []
    for idx, item in enumerate(collected[:36], start=1):
        final_items.append(
            {
                "id": idx,
                "cat": item["cat"],
                "source": item["source"],
                "age": item["age"],
                "title": item["title"],
                "summary": item["summary"],
            }
        )

    today = datetime.date.today().isoformat()
    payload = {
        "updatedAt": f"Frissítve: {today}",
        "items": final_items,
    }

    out_path = Path("news.json")
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Kész: {len(final_items)} hír mentve a news.json fájlba.")


if __name__ == "__main__":
    main()
