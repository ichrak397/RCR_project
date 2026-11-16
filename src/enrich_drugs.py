import os
import re
import unicodedata
from copy import copy
import openpyxl
import pandas as pd


possible_paths = [
    "drugs(1).xlsx",
    os.path.join("docs", "drugs.xlsx"),
    os.path.join("data", "drugs.xlsx"),
    os.path.join(os.path.expanduser("~"), "Downloads", "drugs.xlsx"),
]
EXCEL_PATH = next((p for p in possible_paths if os.path.exists(p)), None)
if not EXCEL_PATH:
    raise FileNotFoundError("drugs(1).xlsx not found in the project or Downloads folder. Please download it from the official source and place it in the project directory.")

os.makedirs("docs", exist_ok=True)
OUTPUT_EXCEL = os.path.join("docs", "drugs_filled.xlsx")
OUTPUT_CSV = os.path.join("docs", "drugs.csv")

wb = openpyxl.load_workbook(EXCEL_PATH)
ws = wb["Médicaments"]
headers = {ws.cell(1, col).value: col for col in range(1, ws.max_column + 1)}

def normalize(text):
    if not isinstance(text, str):
        return ""
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("utf-8")
    return text.lower().strip()

txt_records = []
for root, dirs, files in os.walk("."):
    dirs[:] = [d for d in dirs if d not in (".git", "venv", ".venv", "__pycache__")]
    for fname in files:
        if fname.endswith(".txt") and "requirements" not in fname.lower():
            fpath = os.path.join(root, fname)
            with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
            txt_records.append((normalize(fname), normalize(content), content))

def extract_tier4_info(dci, brands_str):
    dci_norm = normalize(dci)
    brands = [normalize(b) for b in str(brands_str or "").split("/") if b.strip()]
    search_terms = [dci_norm] + brands

    prices = []
    remb_set = set()
    labs_set = set()

    for fname_norm, content_norm, raw_content in txt_records:
        if any(term and term in (fname_norm + " " + content_norm) for term in search_terms):
            for line in raw_content.splitlines():
                line_low = normalize(line)
                if any(k in line_low for k in ("ppa", "prix")):
                    for n in re.findall(r"\d+(?:[.,]\d+)?", line):
                        val = float(n.replace(",", "."))
                        if val > 10:
                            prices.append(val)
                if any(k in line_low for k in ("rembours", "cnas", "tarif")):
                    val = line.split(":", 1)[-1].strip() if ":" in line else line.strip()
                    if val:
                        remb_set.add(val)
                if any(k in line_low for k in ("laboratoire", "fabricant", "detenteur")):
                    val = line.split(":", 1)[-1].strip() if ":" in line else line.strip()
                    if val:
                        labs_set.add(val)

    prix_str = f"{min(prices):.2f} DA - {max(prices):.2f} DA" if prices else "À vérifier (Tier 4)"
    remb_str = " | ".join(sorted(remb_set)) if remb_set else "À vérifier (Tier 4)"
    labs_str = " / ".join(sorted(labs_set)) if labs_set else "À vérifier (Tier 4)"
    return prix_str, remb_str, labs_str

def parse_remarques(row_num, raw_remarque):
    note = str(raw_remarque or "").strip()

    source_tag = chr(91) + "Source:"
    end_tag = chr(93)
    source_str = ""
    start_idx = note.find(source_tag)
    if start_idx != -1:
        end_idx = note.find(end_tag, start_idx)
        if end_idx != -1:
            source_str = note[start_idx:end_idx + 1]
            note_clean = (note[:start_idx] + note[end_idx + 1:]).strip()
        else:
            source_str = note[start_idx:]
            note_clean = note[:start_idx].strip()
    else:
        note_clean = note

    parts = [p.strip() for p in note_clean.split(" - ")]

    statut = parts[0] if len(parts) >= 1 else ""
    formes = ""
    contre_ind = ""
    remarque_parts = []

    if row_num == 37:
        formes = "Association fixe (ex: 300/12,5mg); forme seule 25mg non commercialisée"
        contre_ind = "Déséquilibre hydro-électrolytique, hypokaliémie, insuffisance rénale sévère"
        if len(parts) > 1:
            remarque_parts.append(parts[1])
    else:
        formes = parts[1] if len(parts) >= 2 else ""
        if len(parts) >= 3:
            sub_parts = [s.strip() for s in parts[2].split(";")]
            if len(sub_parts) >= 2:
                if row_num == 1:
                    remarque_parts.append("Antalgique / Antipyrétique — " + sub_parts[0])
                else:
                    remarque_parts.append(sub_parts[0])
                contre_ind = "; ".join(sub_parts[1:])
            else:
                txt = sub_parts[0]
                if any(k in txt.lower() for k in ("risque", "allergie", "contre-indiqué")):
                    contre_ind = txt
                    if row_num == 6:
                        remarque_parts.append("AINS salicylé / Antiagrégant plaquettaire (à faible dose)")
                    elif row_num == 14:
                        remarque_parts.append("Pénicilline + inhibiteur de bêta-lactamases")
                else:
                    remarque_parts.append(txt)
                    if row_num == 40:
                        contre_ind = "Hépatite aiguë, cirrhose active, dépression sévère"

    if source_str:
        remarque_parts.append(source_str)

    return statut, formes, contre_ind, " ".join(remarque_parts).strip()

for r in range(2, ws.max_row + 1):
    row_num = ws.cell(r, headers["N°"]).value
    if row_num is None:
        continue

    dci = ws.cell(r, headers["DCI (nom de la substance)"]).value
    atc = str(ws.cell(r, headers["code_ATC (indicatif)"]).value or "").strip()
    brands = ws.cell(r, headers["Noms commerciaux"]).value
    raw_rem = ws.cell(r, headers["Remarques"]).value

    statut, formes, contre_ind, new_rem = parse_remarques(row_num, raw_rem)
    prix_str, remb_str, labs_str = extract_tier4_info(dci, brands)

    updates = {
        "Remarques": new_rem,
        "statut_ordonnance": statut,
        "formes_et_dosages": formes,
        "remboursement_cnas": remb_str,
        "fourchette_prix_ppa": prix_str,
        "laboratoires_principaux": labs_str,
        "contre_indications_et_risques": contre_ind,
     
     
    }

    template_cell = ws.cell(r, headers["Remarques"])
    for col_name, val in updates.items():
        cell = ws.cell(r, headers[col_name])
        cell.value = val
        if template_cell.has_style:
            cell.font = copy(template_cell.font)
            cell.fill = copy(template_cell.fill)
            cell.border = copy(template_cell.border)
            cell.alignment = copy(template_cell.alignment)

for col_idx in range(8, 17):
    col_letter = openpyxl.utils.get_column_letter(col_idx)
    ws.column_dimensions[col_letter].width = 32

wb.save(OUTPUT_EXCEL)

df_export = pd.read_excel(OUTPUT_EXCEL, sheet_name="Médicaments").dropna(subset=["N°"])
df_export["N°"] = df_export["N°"].astype(int)
df_export.to_csv(OUTPUT_CSV, index=False, encoding="utf-8-sig")

print("done")
print("  Excel:", OUTPUT_EXCEL)
print(" CSV:", OUTPUT_CSV)