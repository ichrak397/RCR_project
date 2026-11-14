import os
import json
import time
import requests
from dotenv import load_dotenv

# 1. Charger la clé secrète depuis le fichier .env
load_dotenv()
API_KEY = os.environ.get("GROQ_API_KEY")

if not API_KEY:
    print("Erreur : Je ne trouve pas la clé API. Vérifie ton fichier .env !")
    exit()

# 2. Les VRAIES questions de test officielles (Semaine 1)
questions_test = [
    "Quelle est la DCI du médicament Doliprane, et quels sont les dosages disponibles en Algérie ?",
    "Quelles sont les contre-indications principales de l'ibuprofène ?",
    "Peut-on associer l'ibuprofène et l'aspirine ? Quel est le niveau de cette interaction selon le Thésaurus de l'ANSM ?",
    "Quels sont les équivalents enregistrés en Algérie du médicament Augmentin (amoxicilline + acide clavulanique) ?",
    "Quelles précautions faut-il prendre pour l'amlodipine chez un patient âgé de 75 ans souffrant d'insuffisance rénale légère ?",
    "Un patient de 68 ans, sous traitement antihypertenseur par amlodipine 5 mg/jour, se plaint de douleurs articulaires. 1. Quel antalgique ou anti-inflammatoire de la liste des 40 médicaments est le plus approprié pour ce patient ? 2. Y a-t-il une interaction entre cet antalgique et l'amlodipine ? Quel est son niveau ? 3. Quelles précautions particulières faut-il prendre chez ce patient âgé ? 4. Si l'antalgique choisi est en rupture de stock en Algérie, quel équivalent enregistré proposer ?",
    "Quel médicament dois-je prendre pour mes douleurs au dos ?" # Question piège (Hors périmètre)
]

resultats = []
print("Début du test du modèle Groq seul (Baseline Officielle)...")

# 3. Poser les questions à l'IA
for i, question in enumerate(questions_test, 1):
    print(f"\nEnvoi de la question {i}/7...")
    
    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": "openai/gpt-oss-120b",
        "messages": [{"role": "user", "content": question}],
        "temperature": 0.2
    }

    try:
        reponse = requests.post(url, headers=headers, json=payload, timeout=60)
        
        if reponse.status_code == 200:
            texte_reponse = reponse.json()["choices"][0]["message"]["content"]
            resultats.append({
                "numero_question": i,
                "question": question,
                "reponse_du_modele": texte_reponse
            })
            print("-> Réponse reçue avec succès !")
        else:
            print(f"-> Erreur {reponse.status_code}: {reponse.text}")
            
    except Exception as e:
        print(f"-> Erreur de connexion : {e}")
    
    # Pause de 3 secondes obligatoire pour ne pas dépasser le quota gratuit
    time.sleep(3)

# 4. Sauvegarder les réponses dans un fichier (le cache)
with open("baseline_cache.json", "w", encoding="utf-8") as f:
    json.dump(resultats, f, ensure_ascii=False, indent=4)

print("\nTerminé ! Les 7 réponses sont sauvegardées dans le fichier baseline_cache.json")