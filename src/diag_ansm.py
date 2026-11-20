"""Affiche (et enregistre dans data/diag_ansm.txt) le texte autour de 2 substances
dans le Thésaurus ANSM nettoyé, pour voir comment le tableau est écrit.
Usage:  python src/diag_ansm.py"""
import re, pathlib

SRC = pathlib.Path("data/clean/thesaurus_ansm_2026.txt")
OUT = pathlib.Path("data/diag_ansm.txt")
lines = SRC.read_text(encoding="utf-8", errors="ignore").splitlines()
out = [f"Fichier: {SRC} | {len(lines)} lignes", ""]


def show(label, pattern, before=3, after=45):
    out.append("=" * 70)
    out.append(f"SUBSTANCE: {label}")
    for i, l in enumerate(lines):
        if re.fullmatch(pattern, l.strip(), re.I):
            for j in range(max(0, i - before), min(len(lines), i + after)):
                out.append(f"{j}: {lines[j][:110]!r}")
            return
    out.append("Pas de ligne exacte. Lignes qui contiennent le nom (max 10):")
    n = 0
    for i, l in enumerate(lines):
        if re.search(pattern, l, re.I):
            out.append(f"{i}: {l[:110]!r}")
            n += 1
            if n >= 10:
                break


show("IBUPROFENE", r"IBUPROF.NE")
show("SPIRONOLACTONE", r"SPIRONOLACTONE")
OUT.write_text("\n".join(out), encoding="utf-8")
print("\n".join(out))
print(f"\n--> Résultat enregistré dans {OUT} (ouvre-le dans VS Code pour copier)")