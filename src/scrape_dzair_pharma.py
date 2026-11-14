import os
import re
import time
import unicodedata
from datetime import datetime
from urllib.parse import quote_plus, urljoin
import requests
import pandas as pd
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager

BASE_URL = "https://www.dzair-pharma.net"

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
                elif '/medicament/enregistrement/' in loc:
                    collected.append(loc)
    except Exception as e:
        print(f" Alerte sitemap : {e}")
    return list(dict.fromkeys(collected))

def search_via_endpoint(dci_name, headers):
    found = []
    query_term = dci_name.split('(')[0].split('+')[0].strip()
    search_url = f"{BASE_URL}/recherche?q={quote_plus(query_term)}"
    try:
        resp = requests.get(search_url, headers=headers, timeout=15)
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, 'html.parser')
            for a in soup.find_all('a', href=True):
                href = a['href']
                if '/medicament/enregistrement/' in href:
                    full_url = urljoin(BASE_URL, href)
                    if full_url not in found:
                        found.append(full_url)
    except Exception:
        pass
    return found

def find_candidate_urls(dci_name, all_med_urls, headers):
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

    if not candidates:
        candidates.extend(search_via_endpoint(dci_name, headers))

    def rank_url(u):
        slug = u.lower()
        combo_penalty = 0
        if "+" not in clean_dci and any(w in slug for w in ["codeine", "tramadol", "cafeine", "clavulanique"]):
            combo_penalty = 1
        form_penalty = 0 if ("comprime" in slug or "gelule" in slug) else 1
        return (combo_penalty, form_penalty, len(slug))

    candidates.sort(key=rank_url)
    return candidates[:5]

def parse_dzair_fiche(html_source):
    soup = BeautifulSoup(html_source, 'html.parser')
    layout = soup.find('div', class_='fiche-layout')
    if not layout:
        return []

    lines = []

    h1 = soup.find('h1')
    if h1 and h1.get_text(strip=True):
        lines.append(f"Titre fiche : {re.sub(r'\s+', ' ', h1.get_text(strip=True))}")

    main_div = layout.find('div', class_='fiche-main')
    if main_div:
        for section in main_div.find_all('section', class_='fiche-box'):
            sec_title_tag = section.find('h2', class_='fiche-box-title')
            if sec_title_tag:
                lines.append(f"\n[{sec_title_tag.get_text(strip=True)}]")
            table = section.find('table', class_='fiche-table')
            if table:
                for tr in table.find_all('tr'):
                    th = tr.find('th')
                    td = tr.find('td')
                    if th and td:
                        label = re.sub(r'\s+', ' ', th.get_text(" ", strip=True))
                        val = re.sub(r'\s+', ' ', td.get_text(" ", strip=True))
                        if label and val:
                            lines.append(f"{label} : {val}")

    aside_body = layout.find('div', class_='fiche-aside-body')
    if aside_body:
        labels = aside_body.find_all('div', class_='fiche-aside-label')
        for lbl in labels:
            if 'PPA' in lbl.get_text(strip=True):
                next_div = lbl.find_next_sibling('div')
                if next_div:
                    ppa_val = re.sub(r'\s+', ' ', next_div.get_text(" ", strip=True))
                    lines.append(f"\nPrix public (PPA) : {ppa_val}")

    return lines

def is_file_complete(file_path):
    if not os.path.exists(file_path):
        return False, None
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()
    valid_lines = [l for l in content.splitlines() if ':' in l]
    if len(valid_lines) >= 8:
        url_match = re.search(r'^URL\s*:\s*(.+)$', content, re.MULTILINE)
        saved_url = url_match.group(1).strip() if url_match else "Non trouvé"
        return True, saved_url
    return False, None

def main():
    folder_path = os.path.join('data', 'raw', 'portals', 'dzair_pharma')
    os.makedirs(folder_path, exist_ok=True)

    df = pd.read_csv('drugs.csv')
    today_date = datetime.today().strftime('%Y-%m-%d')
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'
    }

    all_med_urls = None
    driver = None
    provenance_data = []

    def get_page_html(target_url):
        nonlocal driver
        try:
            resp = requests.get(target_url, headers=headers, timeout=15)
            resp.encoding = 'utf-8'
            if resp.status_code == 200 and 'fiche-layout' in resp.text:
                return resp.text, resp.url
        except Exception:
            pass

        if driver is None:
            chrome_options = Options()
            chrome_options.add_argument("--start-maximized")
            driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=chrome_options)
        driver.get(target_url)
        time.sleep(2.5)
        return driver.page_source, driver.current_url

    try:
        for index, row in df.iterrows():
            drug_name = str(row['DCI (nom de la substance)']).strip()
            safe_name = drug_name.replace(' ', '_').replace('+', 'et').replace('/', '_')
            file_path = os.path.join(folder_path, f"{safe_name}_dzair_pharma.txt")

            complete, existing_url = is_file_complete(file_path)
            if complete:
                provenance_data.append({
                    'drug': drug_name,
                    'source name': 'dzair-pharma',
                    'tier': 4,
                    'URL': existing_url,
                    'download date': today_date,
                    'terms of use': 'Robots.txt: Allow / | Usage académique non commercial'
                })
                print(f"[{index+1}/{len(df)}] {drug_name} : Déjà complet")
                continue

            if all_med_urls is None:
                print("Chargement du sitemap dzair-pharma.net...")
                all_med_urls = fetch_sitemap_urls(f"{BASE_URL}/sitemap-index.xml", headers)
                print(f"{len(all_med_urls)} URLs indexées.\n")

            candidates = find_candidate_urls(drug_name, all_med_urls, headers)
            real_url = "Non trouvé"
            extracted_lines = []

            for candidate_url in candidates:
                try:
                    html_source, final_url = get_page_html(candidate_url)
                    lines = parse_dzair_fiche(html_source)
                    if len([l for l in lines if ':' in l]) >= 6:
                        real_url = final_url
                        extracted_lines = lines
                        break
                except Exception:
                    continue

            extracted_text = f"--- Données pour {drug_name} extraites de dzair-pharma ---\n\n"
            if extracted_lines:
                extracted_text += f"Source : dzair-pharma\nURL : {real_url}\n\n" + "\n".join(extracted_lines) + "\n"
                fields_count = len([l for l in extracted_lines if ':' in l])
                status = f" Extrait ({fields_count} champs)"
            else:
                extracted_text += "Médicament non disponible ou fiche incomplète.\n"
                status = "Non trouvé"

            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(extracted_text)

            provenance_data.append({
                'drug': drug_name,
                'source name': 'dzair-pharma',
                'tier': 4,
                'URL': real_url,
                'download date': today_date,
                'terms of use': 'Robots.txt: Allow / | Usage académique non commercial'
            })
            print(f"[{index+1}/{len(df)}] {drug_name} : {status}")
            time.sleep(0.3)

    finally:
        if driver is not None:
            driver.quit()

        master_excel = 'Provenance_Sheet_Tier4_All.xlsx'
        new_df = pd.DataFrame(provenance_data)
        if os.path.exists(master_excel):
            old_df = pd.read_excel(master_excel)
            old_df = old_df[old_df['source name'] != 'dzair-pharma']
            final_df = pd.concat([old_df, new_df], ignore_index=True)
        else:
            final_df = new_df

        final_df.to_excel(master_excel, index=False)
        print(f"\n dzair-pharma terminé ! Fichiers dans {folder_path} et Excel mis à jour : {master_excel}")

if __name__ == "__main__":
    main()