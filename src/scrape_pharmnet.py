import os
import re
import time
import unicodedata
from datetime import datetime
import requests
import pandas as pd
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager

BRAND_ALIASES = {
    "acide acétylsalicylique": ["aspegic", "aspirine", "kardegic"],
    "méloxicam": ["mobic", "melox", "mexia"],
    "néfopam": ["acupan", "nefopam"],
    "céfixime": ["oroken", "winex", "megacef", "cefix"],
    "céfuroxime": ["zinnat", "xilom", "cefurox"],
    "ceftriaxone": ["rocephine", "triaxone", "ceftrex"],
    "cotrimoxazole (sulfaméthoxazole + triméthoprime)": ["bactrim", "cotrim", "sulfamethoxazole"],
    "clindamycine": ["dalacine", "clinda"],
    "nébivolol": ["temerit", "nebilet", "nebilox"],
    "spironolactone": ["aldactone", "spirono"],
    "méthyldopa": ["aldomet", "dopegyt"]
}

def normalize_text(text):
    no_accents = ''.join(
        c for c in unicodedata.normalize('NFKD', str(text))
        if not unicodedata.combining(c)
    )
    return no_accents.lower().strip()

def fetch_sitemap_urls(sitemap_url, headers, collected=None):
    if collected is None:
        collected = []
    try:
        resp = requests.get(sitemap_url, headers=headers, timeout=20)
        resp.encoding = 'utf-8'
        if resp.status_code == 200:
            for loc in re.findall(r'<loc>(.*?)</loc>', resp.text):
                loc = loc.strip()
                if loc.endswith('.xml'):
                    fetch_sitemap_urls(loc, headers, collected)
                elif '/m-' in loc:
                    collected.append(loc)
    except Exception as e:
        print(f" Alerte sitemap : {e}")
    return list(dict.fromkeys(collected))

def find_candidate_urls(dci_name, all_med_urls):
    clean_dci = normalize_text(dci_name)
    candidates = []

    if "+" in clean_dci:
        parts = [re.findall(r'[a-z0-9]+', p) for p in clean_dci.split('+')]
        all_tokens = [t for sub in parts for t in sub if len(t) > 2]
        first_tokens = [t for t in parts[0] if len(t) > 2]
        keyword_sets = [all_tokens, first_tokens]
    else:
        keyword_sets = [[t for t in re.findall(r'[a-z0-9]+', clean_dci) if len(t) > 2]]

    for tokens in keyword_sets:
        if not tokens:
            continue
        for u in all_med_urls:
            if all(tok in u.lower() for tok in tokens) and u not in candidates:
                candidates.append(u)

    for alias in BRAND_ALIASES.get(dci_name, []):
        for u in all_med_urls:
            if alias in u.lower() and u not in candidates:
                candidates.append(u)

    candidates.sort(key=lambda u: ('comprime' not in u.lower() and 'gelule' not in u.lower(), len(u)))
    return candidates[:5]

def parse_drug_card(html_source):
    soup = BeautifulSoup(html_source, 'html.parser')
    lines = []

    h2 = soup.find('h2')
    if h2 and h2.get_text(strip=True):
        lines.append(f"Nom commercial : {h2.get_text(strip=True)}")

    card = soup.find('div', class_='card')
    if card:
        for r in card.find_all('div', recursive=False):
            spans = r.find_all('span', recursive=False)
            if len(spans) >= 2:
                label = spans[-2].get_text(strip=True)
                val = spans[-1].get_text(strip=True)
                if label and val:
                    lines.append(f"{label} : {val}")

    page_text = soup.get_text("\n", strip=True)
    for marker in ["Prix public (PPA)", "Tarif de référence"]:
        if marker in page_text:
            part = page_text.split(marker)[1].strip().split("\n")[0]
            lines.append(f"{marker} : {part}")

    return lines

def is_file_complete(file_path):
    if not os.path.exists(file_path):
        return False, None
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()
    valid_lines = [l for l in content.splitlines() if ':' in l]
    if len(valid_lines) >= 6:
        url_match = re.search(r'^URL\s*:\s*(.+)$', content, re.MULTILINE)
        saved_url = url_match.group(1).strip() if url_match else "Non trouvé"
        return True, saved_url
    return False, None

def main():
    folder_path = os.path.join('data', 'raw', 'portals', 'pharmnet')
    os.makedirs(folder_path, exist_ok=True)

    df = pd.read_csv('drugs.csv')
    today_date = datetime.today().strftime('%Y-%m-%d')
    headers = {'User-Agent': 'Mozilla/5.0'}

    all_med_urls = None
    driver = None
    provenance_data = []

    try:
        for index, row in df.iterrows():
            drug_name = str(row['DCI (nom de la substance)']).strip()
            safe_name = drug_name.replace(' ', '_').replace('+', 'et').replace('/', '_')
            file_path = os.path.join(folder_path, f"{safe_name}_pharmnet.txt")

            complete, existing_url = is_file_complete(file_path)
            if complete:
                provenance_data.append({
                    'drug': drug_name,
                    'source name': "Pharm'Net",
                    'tier': 4,
                    'URL': existing_url,
                    'download date': today_date,
                    'terms of use': 'Robots.txt: Allow / | Usage professionnel'
                })
                print(f"[{index+1}/{len(df)}] {drug_name} :  Déjà complet")
                continue

    
            if all_med_urls is None:
                print(" Chargement du sitemap Pharm'Net...")
                all_med_urls = fetch_sitemap_urls("https://pharmnet-dz.com/sitemap.xml", headers)
                print(f" {len(all_med_urls)} URLs indexées.\n")

            if driver is None:
                chrome_options = Options()
                chrome_options.add_argument("--start-maximized")
                driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=chrome_options)

            candidates = find_candidate_urls(drug_name, all_med_urls)
            real_url = "Non trouvé"
            extracted_lines = []

            for candidate_url in candidates:
                try:
                    driver.get(candidate_url)
                    time.sleep(3.5)
                    lines = parse_drug_card(driver.page_source)
                    if len(lines) >= 5:
                        real_url = driver.current_url
                        extracted_lines = lines
                        break
                except Exception:
                    continue

            extracted_text = f"--- Données pour {drug_name} extraites de Pharm'Net ---\n\n"
            if extracted_lines:
                extracted_text += f"Source : Pharm'Net\nURL : {real_url}\n\n" + "\n".join(extracted_lines) + "\n"
                status = f" Extrait ({len(extracted_lines)} champs)"
            else:
                extracted_text += "Médicament non disponible ou fiche incomplète.\n"
                status = " Non trouvé"

            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(extracted_text)

            provenance_data.append({
                'drug': drug_name,
                'source name': "Pharm'Net",
                'tier': 4,
                'URL': real_url,
                'download date': today_date,
                'terms of use': 'Robots.txt: Allow / | Usage professionnel'
            })
            print(f"[{index+1}/{len(df)}] {drug_name} : {status}")

    finally:
        if driver is not None:
            driver.quit()

        master_excel = 'Provenance_Sheet_Tier4_All.xlsx'
        new_df = pd.DataFrame(provenance_data)
        if os.path.exists(master_excel):
            old_df = pd.read_excel(master_excel)
            old_df = old_df[old_df['source name'] != "Pharm'Net"]
            final_df = pd.concat([old_df, new_df], ignore_index=True)
        else:
            final_df = new_df

        final_df.to_excel(master_excel, index=False)
        print(f"\n Pharm'Net terminé (40/40) ! Fichiers dans {folder_path} et Excel mis à jour : {master_excel}")

if __name__ == "__main__":
    main()