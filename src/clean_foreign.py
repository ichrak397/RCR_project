try:
    import pymupdf as fitz
except ImportError:
    import fitz
import pathlib, re, csv
from collections import Counter

RAW = pathlib.Path("data/raw/foreign")
CLEAN = pathlib.Path("data/clean")
REPORT = pathlib.Path("data/clean_report.csv")
CLEAN.mkdir(parents=True, exist_ok=True)

FR = {"le", "la", "les", "des", "du", "et", "est", "pour", "dans", "avec",
      "une", "sur", "par", "pas", "au", "aux", "ce", "ces"}
EN = {"the", "and", "of", "to", "in", "is", "for", "with", "by", "not",
      "be", "are", "this", "that", "may", "should", "patients"}

# Lignes à ne JAMAIS supprimer (niveaux d'interaction du Thésaurus ANSM)
PROTEGE = ("contre-indication", "association déconseillée",
           "précaution d'emploi", "à prendre en compte")


def langue(texte):
    mots = re.findall(r"[a-zàâçéèêëîïôûùüÿœ]+", texte.lower())[:8000]
    if not mots:
        return ""
    fr = sum(m in FR for m in mots)
    en = sum(m in EN for m in mots)
    return "fr" if fr > en else "en"


def en_tetes_pieds(pages):
    """Lignes répétées sur >= 60 % des pages, parmi les 3 premières
    et les 3 dernières lignes de chaque page."""
    n = len(pages)
    if n < 5:
        return set()
    compteur = Counter()
    for p in pages:
        lignes = [l.strip() for l in p.splitlines() if l.strip()]
        for l in set(lignes[:3] + lignes[-3:]):
            compteur[l] += 1
    return {l for l, c in compteur.items()
            if c >= 0.6 * n and len(l) < 100
            and not any(k in l.lower() for k in PROTEGE)}


def nettoyer(pages):
    repetees = en_tetes_pieds(pages)
    sortie = []
    for p in pages:
        lignes = []
        for l in p.splitlines():
            s = l.strip()
            if s in repetees:
                continue
            if re.fullmatch(r"(page\s*)?\d+\s*(/|sur|of)?\s*\d*", s, re.I):
                continue  # numéro de page seul
            lignes.append(l.rstrip())
        sortie.append("\n".join(lignes))
    return "\n\n".join(sortie)

def normaliser(texte):
    """Correct confirmed missing spaces in extracted PDF text."""
    replacements = {
        "vitroand": "vitro and",
        "vivostudies": "vivo studies",
        "aeruginosainfection": "aeruginosa infection",
    }

    for old, new in replacements.items():
        texte = texte.replace(old, new)

    return texte

rapport = []
for pdf in sorted(RAW.glob("*.pdf")):
    out = CLEAN / (pdf.stem + ".txt")
    try:
        doc = fitz.open(pdf)
        pages = [page.get_text() for page in doc]
        texte = normaliser(nettoyer(pages))
        nb_pages = len(doc)
    except Exception as e:
        rapport.append([pdf.name, 0, 0, 0, "", f"ERREUR: {e}"])
        print(pdf.name, "-> ERREUR:", e)
        continue
    out.write_text(texte, encoding="utf-8")
    par_page = len(texte) // max(nb_pages, 1)
    statut = "OK" if par_page >= 200 else "VERIFIER_OCR"
    rapport.append([pdf.name, nb_pages, len(texte), par_page, langue(texte), statut])
    print(pdf.name, "|", nb_pages, "pages |", len(texte), "car. |",
          langue(texte), "|", statut)

with open(REPORT, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["fichier_pdf", "pages", "caracteres", "car_par_page",
                "langue", "statut"])
    w.writerows(rapport)
print("Fini:", len(rapport), "fichiers. Rapport:", REPORT)