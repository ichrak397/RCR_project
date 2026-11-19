import json, re, sys

path = "data/records/ansm_records.jsonl"
thesaurus_file = sys.argv[1] if len(sys.argv) > 1 else None   # ex: thesaurus_ansm_2024-06.pdf

rows = [json.loads(l) for l in open(path, encoding="utf-8")]
entry = re.compile(r"^\+ [A-Z\u00c0-\u00dd]", re.M)       # ligne d'interaction: "+ PARTENAIRE"

# 1) heading uniforme: "page N" (le N vient du chunk_id)
for r in rows:
    m = re.search(r"_p(\d+)$", r["chunk_id"])
    if m:
        r["heading"] = "page " + str(int(m.group(1)))

# 2) pages d'introduction du Thesaurus (avant la 1re ligne "+ PARTENAIRE"): section = Autre
th = [r for r in rows if r["chunk_id"].startswith("ansm_thesaurus_p")]
first = next((int(re.search(r"_p(\d+)$", r["chunk_id"]).group(1)) for r in th if entry.search(r["text"])), None)
n_intro = 0
if first:
    for r in th:
        if int(re.search(r"_p(\d+)$", r["chunk_id"]).group(1)) < first:
            r["section"] = "Autre"; n_intro += 1

# 3) nom de fichier reel
if thesaurus_file:
    for r in th:
        r["file"] = thesaurus_file

with open(path, "w", encoding="utf-8", newline="\n") as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
print("records:", len(rows), "| 1re page avec interactions:", first, "| pages intro -> Autre:", n_intro)