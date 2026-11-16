import re
import unicodedata
import pandas as pd

NOM_FILE = "clean_NOMENCLATURE.VERSION.AOUT_.2026-.xlsx"
XLSX_TARGET = "docs/drugs.xlsx"
CSV_TARGET = "docs/drugs.csv"

def normalize(text):
    if pd.isna(text):
        return ""
    text = str(text).upper().strip()
    text = "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")
    text = re.sub(r"[^A-Z0-9\s/+-]", " ", text)
    return re.sub(r"\s+", " ", text).strip()

df_nom = pd.read_excel(NOM_FILE, sheet_name="Nomenclature Aout 2026", header=15)
df_nr = pd.read_excel(NOM_FILE, sheet_name="Non Renouvelés ", header=11)
df_ret = pd.read_excel(NOM_FILE, sheet_name="Retraits", header=10)

df_nom.columns = [str(c).strip() for c in df_nom.columns]
df_nr.columns = [str(c).strip() for c in df_nr.columns]
df_ret.columns = [str(c).strip() for c in df_ret.columns]

df_nom["_dci_norm"] = df_nom["DENOMINATION COMMUNE INTERNATIONALE"].apply(normalize)
df_nr["_dci_norm"] = df_nr["DENOMINATION COMMUNE INTERNATIONALE"].apply(normalize)
df_ret["_dci_norm"] = df_ret["DENOMINATION COMMUNE INTERNATIONALE"].apply(normalize)

def get_tokens(dci_raw):
    tokens = [normalize(p) for p in re.split(r"[/+,;]|\(|\)", str(dci_raw)) if len(normalize(p)) >= 4]
    main_dci = normalize(dci_raw)
    if main_dci and main_dci not in tokens:
        tokens.insert(0, main_dci)
    return tokens

def filter_matching_rows(df, dci_raw):
    tokens = get_tokens(dci_raw)
    if not tokens:
        return df.iloc[0:0]
    mask = df["_dci_norm"].apply(
        lambda item: bool(item) and any(tok == item or f" {tok} " in f" {item} " for tok in tokens)
    )
    return df[mask]

def extract_all_nomenclature_fields(dci_raw):
    m_nom = filter_matching_rows(df_nom, dci_raw)
    
    # 1. liste_reglementaire (LISTE I / LISTE II / STUPEFIANT)
    listes = sorted({str(v).strip().upper() for v in m_nom["LISTE"].dropna() if str(v).strip()})
    liste_str = " / ".join(listes) if listes else "Non renseigné (Tier 1)"
    
    circuits = set()
    for col in ["P1", "P2"]:
        for v in m_nom[col].dropna():
            val = str(v).strip().upper()
            if val in ["HOP", "OFF"]:
                circuits.add("Hôpital (HOP)" if val == "HOP" else "Officine (OFF)")
    circuit_str = " + ".join(sorted(circuits)) if circuits else "Non renseigné (Tier 1)"
    
    statuts = set()
    for v in m_nom["STATUT"].dropna():
        val = str(v).strip().upper()
        if val == "F":
            statuts.add("Fabrication locale (F)")
        elif val == "I":
            statuts.add("Importation (I)")
    statut_str = " + ".join(sorted(statuts)) if statuts else "Non renseigné (Tier 1)"
    
    m_nr = filter_matching_rows(df_nr, dci_raw)
    nr_count = len(m_nr)

    m_ret = filter_matching_rows(df_ret, dci_raw)
    ret_count = len(m_ret)
    motifs = sorted({str(v).strip() for v in m_ret["MOTIF DE RETRAIT"].dropna() if str(v).strip()})
    if ret_count == 0:
        motifs_str = "Aucun retrait"
    else:
        motifs_str = " | ".join(motifs) if motifs else "Motif non précisé"
        
    return pd.Series([nr_count, ret_count, liste_str, circuit_str, statut_str, motifs_str])

raw_preview = pd.read_excel(XLSX_TARGET, header=None, nrows=10)
header_row = 0
for idx, row in raw_preview.iterrows():
    vals = [str(v).strip().lower() for v in row.values if pd.notna(v)]
    if any("dci" in v or "non_renouveles" in v or "retraits" in v for v in vals):
        header_row = idx
        break

df_drugs = pd.read_excel(XLSX_TARGET, header=header_row)
df_drugs.columns = [str(c).strip() for c in df_drugs.columns]
dci_col = next((c for c in df_drugs.columns if "dci" in c.lower()), df_drugs.columns[1])

cols_to_fill = [
    "non_renouveles_count",
    "retraits_count",
    "liste_reglementaire",
    "circuit_distribution",
    "statut_fabrication",
    "motifs_retrait"
]

df_drugs[cols_to_fill] = df_drugs[dci_col].apply(extract_all_nomenclature_fields)

df_drugs.to_excel(XLSX_TARGET, index=False)
df_drugs.to_csv(CSV_TARGET, index=False, encoding="utf-8-sig")
