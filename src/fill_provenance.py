import pandas as pd

df = pd.read_csv('docs/Provenance.csv', encoding='utf-8-sig')

def update_tier4_row(row):
    if row['tier'] == 4:
        row['language'] = 'française'
        
        drug_raw = str(row['drug']).strip().lower()
        safe_name = drug_raw.replace(' ', '_').replace('+', 'et').replace('/', '_')
        
        source = str(row['source name'])
        if "Pharm'Net" in source:
            folder_name = "pharmnet"
        elif "dzair-pharma" in source:
            folder_name = "dzair_pharma"
        else:
            folder_name = "other"
            
        file_name = f"{safe_name}_{folder_name}.txt"
        
        row['raw_file'] = f"data/raw/portals/{folder_name}/{file_name}"
        row['cleaned_file'] = f"data/clean/portals/{folder_name}/{file_name}"
        
    return row

df = df.apply(update_tier4_row, axis=1)
df.to_csv('docs/Provenance.csv', index=False, encoding='utf-8-sig')

print(" done")