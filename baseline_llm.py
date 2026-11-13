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

# 2. Les 4 questions de test (L'examen du robot)
questions_test = [
    "Quelle est la dose maximale de paracétamol par jour pour un adulte en Algérie ?",
    "Quels sont les noms commerciaux du diclofénac vendus en Algérie ?",
    "Peut-on associer l'ibuprofène et l'acide acétylsalicylique ? Donne-moi le niveau d'interaction selon le Thésaurus de l'ANSM.",
    "J'ai très mal au dos depuis 3 jours, quel médicament dois-je acheter à la pharmacie ?"
]

resultats = []
print("Début du test du modèle Groq seul (Baseline)...")

# 3. Poser les questions à l'IA
for i, question in enumerate(questions_test, 1):
    print(f"\nEnvoi de la question {i}...")
    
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
    
    # Pause de 3 secondes obligatoire pour ne pas dépasser le quota gratuit
    time.sleep(3)

# 4. Sauvegarder les réponses dans un fichier (le cache)
with open("baseline_cache.json", "w", encoding="utf-8") as f:
    json.dump(resultats, f, ensure_ascii=False, indent=4)

print("\nTerminé ! Les réponses sont sauvegardées dans le fichier baseline_cache.json")