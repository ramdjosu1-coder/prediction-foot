# Téléchargement de l'historique de championnats via API-Football
# (Afrique et autres championnats absents de football-data.co.uk)
#
# Pour chaque championnat choisi, le programme récupère les résultats de la
# saison en cours et de la précédente, et les range dans le dossier "donnees".
# prediction.py et direct.py les utilisent ensuite automatiquement.
#
# Coût en requêtes (100 par jour avec l'offre gratuite):
#   - 1 requête par pays pour trouver ses championnats
#   - 2 requêtes par championnat téléchargé (2 saisons)
# Les championnats déjà téléchargés sont ignorés: vous pouvez relancer le
# programme le lendemain pour continuer.

import csv
import json
import os
import re
import time
import urllib.parse
import urllib.request

ADRESSE = "https://v3.football.api-sports.io"
FICHIERS_CLE = ["cle_api.txt", "cle_api.txt.txt"]
DOSSIER = "donnees"
PAUSE = 7  # secondes entre deux requêtes (l'offre gratuite limite le nombre par minute)
REQUETES_MINIMUM = 3  # on s'arrête quand il en reste moins que ça

# Pays d'Afrique les plus suivis (noms anglais, comme dans l'API)
PAYS_AFRIQUE = [
    "Algeria", "Burkina-Faso", "Cameroon", "Congo-DR", "Egypt", "Ghana",
    "Ivory-Coast", "Kenya", "Mali", "Morocco", "Nigeria", "Senegal",
    "South-Africa", "Tanzania", "Tunisia",
]

# On écarte les championnats de dames, de jeunes et les réserves
A_EXCLURE = re.compile(r"women|femin|fémin|\bu\d\d\b|reserve|youth|junior", re.I)


class PlanInsuffisant(Exception):
    """L'offre gratuite n'a pas accès aux données demandées."""


def lire_cle():
    for nom in FICHIERS_CLE:
        if os.path.exists(nom):
            with open(nom, encoding="utf-8-sig") as f:
                cle = f.read().strip()
            if cle:
                return cle
    return None


def texte_erreurs(donnees):
    erreurs = donnees.get("errors")
    if not erreurs:
        return None
    return json.dumps(erreurs, ensure_ascii=False)


def appeler(chemin, cle):
    """Appelle l'API (avec une pause). Retourne (réponse, requêtes restantes ou None)."""
    for essai in range(2):
        requete = urllib.request.Request(
            ADRESSE + chemin,
            headers={"x-apisports-key": cle, "User-Agent": "Mozilla/5.0"},
        )
        with urllib.request.urlopen(requete, timeout=60) as reponse:
            restantes = reponse.headers.get("x-ratelimit-requests-remaining")
            donnees = json.loads(reponse.read().decode("utf-8"))
        erreurs = donnees.get("errors")
        if isinstance(erreurs, dict) and "rateLimit" in erreurs and essai == 0:
            print("  (limite par minute atteinte, pause d'une minute...)")
            time.sleep(65)
            continue
        break
    erreurs = donnees.get("errors")
    if isinstance(erreurs, dict) and "plan" in erreurs:
        raise PlanInsuffisant(erreurs["plan"])
    time.sleep(PAUSE)
    return donnees, restantes


def chercher_ligues(pays, cle):
    """Retourne les championnats (hors coupes, jeunes, dames) d'un pays."""
    chemin = f"/leagues?country={urllib.parse.quote(pays)}&current=true"
    donnees, restantes = appeler(chemin, cle)
    ligues = []
    for item in donnees.get("response", []):
        lg = item["league"]
        if lg.get("type") != "League" or A_EXCLURE.search(lg["name"]):
            continue
        saisons = item.get("seasons", [])
        annees = {s["year"] for s in saisons}
        actuelles = [s["year"] for s in saisons if s.get("current")]
        if not actuelles:
            continue
        ligues.append(
            {
                "id": lg["id"],
                "nom": lg["name"],
                "pays": item["country"]["name"],
                "actuelle": max(actuelles),
                "annees": annees,
            }
        )
    return ligues, donnees, restantes


def lire_resultats(donnees, ligue, annee):
    """Transforme la réponse 'fixtures' en lignes de tableau (matchs terminés)."""
    lignes = []
    for m in donnees.get("response", []):
        if m["fixture"]["status"]["short"] not in ("FT", "AET", "PEN"):
            continue
        # score après 90 minutes (sans prolongations ni tirs au but)
        score = (m.get("score") or {}).get("fulltime") or {}
        buts_d, buts_e = score.get("home"), score.get("away")
        if buts_d is None or buts_e is None:
            buts_d, buts_e = m["goals"]["home"], m["goals"]["away"]
        if buts_d is None or buts_e is None:
            continue
        date = m["fixture"]["date"][:10].split("-")  # AAAA-MM-JJ
        date = f"{date[2]}/{date[1]}/{date[0]}"
        res = "H" if buts_d > buts_e else ("D" if buts_d == buts_e else "A")
        lignes.append(
            [ligue["pays"], ligue["nom"], annee, date, "",
             m["teams"]["home"]["name"], m["teams"]["away"]["name"],
             buts_d, buts_e, res]
        )
    return lignes


def nom_fichier(ligue):
    return os.path.join(DOSSIER, f"A{ligue['id']}.csv")


def telecharger_ligue(ligue, cle):
    """Télécharge la saison en cours et la précédente. Retourne (nombre de matchs, restantes)."""
    annees = [ligue["actuelle"]]
    if ligue["actuelle"] - 1 in ligue["annees"]:
        annees.append(ligue["actuelle"] - 1)
    lignes = []
    restantes = None
    for annee in annees:
        donnees, restantes = appeler(f"/fixtures?league={ligue['id']}&season={annee}", cle)
        erreurs = texte_erreurs(donnees)
        if erreurs:
            print(f"    erreur du serveur: {erreurs}")
            continue
        lignes.extend(lire_resultats(donnees, ligue, annee))
    if not lignes:
        return 0, restantes
    os.makedirs(DOSSIER, exist_ok=True)
    with open(nom_fichier(ligue), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Country", "League", "Season", "Date", "Time", "Home", "Away", "HG", "AG", "Res"])
        w.writerows(lignes)
    return len(lignes), restantes


def enregistrer_noms(ligues):
    """Ajoute les noms des championnats dans donnees/noms_ligues.json (pour le menu)."""
    chemin = os.path.join(DOSSIER, "noms_ligues.json")
    try:
        with open(chemin, encoding="utf-8") as f:
            noms = json.load(f)
    except (OSError, ValueError):
        noms = {}
    for l in ligues:
        noms[f"A{l['id']}"] = f"{l['pays']} - {l['nom']}"
    os.makedirs(DOSSIER, exist_ok=True)
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(noms, f, ensure_ascii=False, indent=1)


def lire_selection(texte, total):
    """'1,3,5-7' -> [0, 2, 4, 5, 6]. Texte vide = tout."""
    texte = texte.strip()
    if not texte:
        return list(range(total))
    choisis = []
    for morceau in texte.split(","):
        morceau = morceau.strip()
        if re.fullmatch(r"\d+", morceau):
            debut = fin = int(morceau)
        elif re.fullmatch(r"\d+\s*-\s*\d+", morceau):
            debut, fin = (int(x) for x in morceau.split("-"))
        else:
            continue
        for n in range(debut, fin + 1):
            if 1 <= n <= total and n - 1 not in choisis:
                choisis.append(n - 1)
    return choisis


def quota_bas(restantes):
    return restantes is not None and restantes.isdigit() and int(restantes) < REQUETES_MINIMUM


def main():
    cle = lire_cle()
    if cle is None:
        print("Fichier 'cle_api.txt' introuvable ou vide.")
        return

    print("Entrez les pays à télécharger, en anglais, séparés par des virgules")
    print("(exemples: Kenya, Senegal, Ivory Coast). Tapez 'afrique' pour une liste de")
    print(f"{len(PAYS_AFRIQUE)} pays africains.")
    saisie = input("Pays: ").strip()
    if saisie.lower() == "afrique":
        pays_liste = PAYS_AFRIQUE
    else:
        pays_liste = [p.strip().replace(" ", "-") for p in saisie.split(",") if p.strip()]
    if not pays_liste:
        return

    # Étape 1: trouver les championnats de chaque pays (1 requête par pays)
    toutes = []
    restantes = None
    try:
        for pays in pays_liste:
            print(f"Recherche des championnats: {pays}...")
            ligues, donnees, restantes = chercher_ligues(pays, cle)
            erreurs = texte_erreurs(donnees)
            if erreurs:
                print(f"  erreur du serveur: {erreurs}")
            elif not ligues:
                print("  aucun championnat trouvé (vérifiez l'orthographe du pays)")
            toutes.extend(ligues)
            if quota_bas(restantes):
                print("Presque plus de requêtes aujourd'hui: arrêt de la recherche.")
                break
    except PlanInsuffisant as erreur:
        print("Votre offre n'a pas accès à ces données:", erreur)
        return
    except Exception as erreur:
        print("Impossible de se connecter:", erreur)
        return

    if not toutes:
        print("Rien à télécharger.")
        return

    # Étape 2: choix des championnats
    print("\nChampionnats trouvés:")
    for i, l in enumerate(toutes, start=1):
        deja = "   [déjà téléchargé]" if os.path.exists(nom_fichier(l)) else ""
        print(f"  {i:2d}. {l['pays']} - {l['nom']} (saison {l['actuelle']}){deja}")
    a_faire = [l for l in toutes if not os.path.exists(nom_fichier(l))]
    print(f"\nRequêtes restantes aujourd'hui: {restantes if restantes is not None else 'inconnu'}")
    print(f"Chaque championnat coûte environ 2 requêtes ({len(a_faire)} restent à télécharger).")
    choix = input("Numéros à télécharger (ex: 1,3,5-8), Entrée = tous: ")
    selection = [toutes[i] for i in lire_selection(choix, len(toutes))]

    # Étape 3: téléchargement
    reussis = []
    try:
        for l in selection:
            if os.path.exists(nom_fichier(l)):
                continue
            print(f"Téléchargement: {l['pays']} - {l['nom']}...")
            nombre, restantes = telecharger_ligue(l, cle)
            if nombre:
                print(f"    {nombre} matchs enregistrés.")
                reussis.append(l)
            else:
                print("    aucun match terminé trouvé.")
            if quota_bas(restantes):
                print("\nPresque plus de requêtes aujourd'hui: relancez le programme demain.")
                break
    except PlanInsuffisant as erreur:
        print("\nVotre offre n'a pas accès à ces saisons:", erreur)
    except Exception as erreur:
        print("\nInterruption:", erreur)

    if reussis:
        enregistrer_noms(reussis)
    print(f"\n{len(reussis)} championnat(s) ajouté(s) dans le dossier '{DOSSIER}'.")
    if restantes is not None:
        print(f"Requêtes restantes aujourd'hui: {restantes}")


if __name__ == "__main__":
    main()
