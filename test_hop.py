import glob
import json
import sys

sys.path.append("src")

from graph_engine import build_from_files, query_multi_hop

triple_files = glob.glob("data/graph/triples_*.jsonl")
print(f"Chargement de {len(triple_files)} fichiers de triples...")
res_build = build_from_files(triple_files, entities_path="data/entities.csv")
G = res_build["graph"]
print(f"Graphe pret : {G.number_of_nodes()} noeuds, {G.number_of_edges()} aretes.\n")

print("--- TEST 1 (2-Hop): BRAND_advil ---")
r1 = query_multi_hop(G, "BRAND_advil")
print(json.dumps(r1, indent=2, ensure_ascii=False))

print("\n--- TEST 2 (2-Hop Doublon DCI): BRAND_advil + BRAND_ultrafen ---")
r2 = query_multi_hop(G, "BRAND_advil", "BRAND_ultrafen")
print(json.dumps(r2, indent=2, ensure_ascii=False))

brands_by_drug = {}
for u, v, d in G.edges(data=True):
    if d.get("predicate") == "CONTIENT":
        brands_by_drug.setdefault(v, []).append(u)

print("\n--- TEST 3 (3-Hop Brand-to-Brand): Recherche automatique d'une interaction ---")
found_demo = False
for b1 in list(brands_by_drug.values())[:15]:
    for b2 in list(brands_by_drug.values())[:15]:
        if b1[0] != b2[0]:
            r3 = query_multi_hop(G, b1[0], b2[0])
            if r3["count"] > 0 and any("3HOP" in item["rule"] for item in r3["results"]):
                print(json.dumps(r3, indent=2, ensure_ascii=False))
                found_demo = True
                break
    if found_demo:
        break