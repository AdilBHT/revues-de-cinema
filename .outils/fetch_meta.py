"""Fetch director / genres / country for each watched film from public Letterboxd pages."""
import csv, json, re, sys, time, urllib.request, html, os

base = sys.argv[1]
out_path = os.path.join(base, "meta.json")
meta = json.load(open(out_path, encoding="utf-8")) if os.path.exists(out_path) else {}

rows = list(csv.DictReader(open(os.path.join(base, "watched.csv"), encoding="utf-8")))
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"

for i, r in enumerate(rows):
    uri = r["Letterboxd URI"]
    if uri in meta and meta[uri].get("ok"):
        continue
    try:
        req = urllib.request.Request(uri, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=20) as resp:
            page = resp.read().decode("utf-8", "replace")
            url = resp.geturl()
        def m(p):
            x = re.search(p, page)
            return html.unescape(x.group(1)) if x else ""
        directors = m(r'<meta name="twitter:data1" content="([^"]*)"')
        genres = re.search(r'"genre":\[([^\]]*)\]', page)
        genres = json.loads("[" + genres.group(1) + "]") if genres else []
        countries = re.findall(r'"@type":"Country","name":"([^"]*)"', page)
        meta[uri] = {"ok": True, "url": url, "directors": [d.strip() for d in directors.split(",") if d.strip()],
                     "genres": genres, "countries": list(dict.fromkeys(countries))}
    except Exception as e:
        meta[uri] = {"ok": False, "error": str(e)}
    print(i + 1, r["Name"], meta[uri].get("directors", meta[uri].get("error")), flush=True)
    json.dump(meta, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    time.sleep(1)

print("done", sum(1 for v in meta.values() if v.get("ok")), "ok /", len(rows))
