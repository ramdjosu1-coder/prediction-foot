# Probabilités en direct - version améliorée
# Pour chaque match en cours, calcule qui a le plus de chances de gagner
# à partir du score, de la minute et (quand c'est possible) de la force des équipes.
#
# Il utilise la clé API de "cle_api.txt" (comme test_api.py).
# Pour la force des équipes, il utilise le dossier "donnees" et prediction.py.
# Chaque actualisation consomme 1 requête sur les 100 du jour (offre gratuite).

import difflib
import json
import math
import os
import re
import unicodedata
import urllib.request

try:
    import prediction  # fournit la force des équipes à partir de l'historique
except Exception:
    prediction = None

ADRESSE = "https://v3.football.api-sports.io"
FICHIERS_CLE = ["cle_api.txt", "cle_api.txt.txt"]

# Valeurs utilisées quand l'équipe n'est pas dans nos données historiques:
# nombre moyen de buts d'une équipe sur 90 minutes (valeurs typiques).
BUTS_DOMICILE_90 = 1.5
BUTS_EXTERIEUR_90 = 1.2

# Statuts d'un match qui se joue en temps normal (1re mi-temps, pause, 2e mi-temps)
STATUTS_TEMPS_NORMAL = {"1H", "HT", "2H"}

# Part des buts marqués en 1re mi-temps (environ 46 %, donc 54 % en 2e mi-temps).
PART_BUTS_1RE_MI_TEMPS = 0.46

# ---------------------------------------------------------------------------
# Reconnaissance des noms d'équipes (le nom de l'API n'est pas toujours
# écrit comme dans les fichiers historiques)
# ---------------------------------------------------------------------------

MOTS_A_RETIRER = {
    "fc", "cf", "ac", "afc", "sc", "fk", "sk", "bk", "if", "cd", "ud",
    "sv", "as", "us", "ss", "ssc", "fsv", "vfb", "vfl", "tsg", "the",
}

# Équipes de jeunes, de dames ou réserves: on ne leur applique JAMAIS la force
# de l'équipe première (une équipe U20 n'a pas le niveau des pros).
MARQUEURS_SECONDAIRES = {"w", "women", "ii", "iii", "b", "res", "reserves", "youth", "junior"}

# Quelques noms très différents d'un site à l'autre (écrits sous forme normalisée)
ALIAS = {
    "manchester united": "man united", "manchester city": "man city",
    "newcastle united": "newcastle", "tottenham hotspur": "tottenham",
    "wolverhampton wanderers": "wolves", "nottingham forest": "nott m forest",
    "paris saint germain": "paris sg", "atletico madrid": "ath madrid",
    "athletic club": "ath bilbao", "real betis": "betis",
    "real sociedad": "sociedad", "borussia dortmund": "dortmund",
    "borussia monchengladbach": "m gladbach", "bayer leverkusen": "leverkusen",
    "eintracht frankfurt": "ein frankfurt", "inter milan": "inter",
    "ac milan": "milan", "as roma": "roma", "olympique marseille": "marseille",
    "olympique lyonnais": "lyon",
}


def normaliser(nom):
    """Met un nom d'équipe sous une forme simple: minuscules, sans accents ni FC/CF."""
    nom = unicodedata.normalize("NFKD", nom).encode("ascii", "ignore").decode().lower()
    nom = re.sub(r"[^a-z0-9 ]", " ", nom)
    return " ".join(m for m in nom.split() if m not in MOTS_A_RETIRER)


def est_equipe_secondaire(nom):
    mots = re.sub(r"[^a-z0-9 ]", " ", nom.lower()).split()
    return any(m in MARQUEURS_SECONDAIRES or re.fullmatch(r"u\d\d", m) for m in mots)


def trouver_equipe(nom_api, noms):
    """Cherche une équipe de l'API dans {nom normalisé: nom réel}. Retourne le nom réel ou None."""
    if est_equipe_secondaire(nom_api):
        return None
    n = normaliser(nom_api)
    n = ALIAS.get(n, n)
    if n in noms:
        return noms[n]
    for candidat in noms:  # un nom contenu dans l'autre (ex: "newcastle")
        court, long_ = sorted((candidat, n), key=len)
        if len(court) >= 4 and f" {court} " in f" {long_} ":
            return noms[candidat]
    proches = difflib.get_close_matches(n, list(noms), n=1, cutoff=0.85)
    return noms[proches[0]] if proches else None


def charger_forces():
    """Charge la force des équipes de tous les championnats du dossier 'donnees'."""
    if prediction is None:
        return {}
    try:
        ligues = prediction.charger_ligues()
    except Exception:
        return {}
    resultat = {}
    for code, matchs in ligues.items():
        try:
            saison, moy_dom, moy_ext, forces = prediction.calculer_forces(matchs)
        except Exception:
            continue
        resultat[code] = {
            "moy_dom": moy_dom,
            "moy_ext": moy_ext,
            "forces": forces,
            "noms": {normaliser(n): n for n in forces},
        }
    return resultat


def chercher_forces_match(dom, ext, ligues):
    """Si les deux équipes sont dans le même championnat connu, retourne
    (buts attendus domicile sur 90 min, buts attendus extérieur sur 90 min). Sinon None."""
    for donnees in ligues.values():
        nom_dom = trouver_equipe(dom, donnees["noms"])
        nom_ext = trouver_equipe(ext, donnees["noms"])
        if nom_dom and nom_ext and nom_dom != nom_ext:
            f = donnees["forces"]
            lam_dom = f[nom_dom]["attaque"] * f[nom_ext]["defense"] * donnees["moy_dom"]
            lam_ext = f[nom_ext]["attaque"] * f[nom_dom]["defense"] * donnees["moy_ext"]
            return lam_dom, lam_ext
    return None


# ---------------------------------------------------------------------------
# Calcul des probabilités
# ---------------------------------------------------------------------------


def part_restante(statut, minute):
    """Part des buts d'un match qui reste à venir (entre 0 et 1) selon la minute."""
    p1 = PART_BUTS_1RE_MI_TEMPS
    if statut == "1H":
        reste_mi_temps = max(45 - minute, 1)  # au moins 1 min (arrêts de jeu)
        return p1 * reste_mi_temps / 45 + (1 - p1)
    if statut == "HT":
        return 1 - p1
    reste = max(90 - minute, 2)  # 2e mi-temps, au moins 2 min d'arrêts de jeu
    return (1 - p1) * reste / 45


def poisson(moyenne, k):
    """Probabilité de marquer exactement k buts."""
    return math.exp(-moyenne) * moyenne**k / math.factorial(k)


def probabilites(part, buts_dom, buts_ext, lam_dom_90, lam_ext_90):
    """Probabilités (domicile, nul, extérieur) à partir du score actuel."""
    lam_dom = lam_dom_90 * part
    lam_ext = lam_ext_90 * part
    victoire_dom = nul = victoire_ext = 0.0
    for i in range(11):  # buts encore à venir pour l'équipe à domicile
        for j in range(11):  # buts encore à venir pour l'équipe à l'extérieur
            p = poisson(lam_dom, i) * poisson(lam_ext, j)
            final_dom, final_ext = buts_dom + i, buts_ext + j
            if final_dom > final_ext:
                victoire_dom += p
            elif final_dom == final_ext:
                nul += p
            else:
                victoire_ext += p
    total = victoire_dom + nul + victoire_ext
    return victoire_dom / total, nul / total, victoire_ext / total


def pourcent(p):
    """Affiche une probabilité sans jamais écrire 0 % ou 100 % (rien n'est certain)."""
    if p > 0.995:
        return ">99 %"
    if p < 0.005:
        return "<1 %"
    return f"{p * 100:.0f} %"


# ---------------------------------------------------------------------------
# Connexion à l'API et affichage
# ---------------------------------------------------------------------------


def lire_cle():
    for nom in FICHIERS_CLE:
        if os.path.exists(nom):
            with open(nom, encoding="utf-8-sig") as f:
                cle = f.read().strip()
            if cle:
                return cle
    return None


def appeler(chemin, cle):
    """Appelle l'API. Retourne (réponse, requêtes restantes aujourd'hui ou None)."""
    requete = urllib.request.Request(
        ADRESSE + chemin,
        headers={"x-apisports-key": cle, "User-Agent": "Mozilla/5.0"},
    )
    with urllib.request.urlopen(requete, timeout=30) as reponse:
        restantes = reponse.headers.get("x-ratelimit-requests-remaining")
        return json.loads(reponse.read().decode("utf-8")), restantes


def lire_matchs(donnees):
    """Transforme la réponse de l'API en une liste simple de matchs."""
    matchs = []
    for m in donnees.get("response", []):
        statut = m["fixture"]["status"]
        buts_d, buts_e = m["goals"]["home"], m["goals"]["away"]
        minute = statut.get("elapsed")
        if buts_d is None or buts_e is None or minute is None:
            continue
        matchs.append(
            {
                "statut": statut.get("short"),
                "minute": minute,
                "dom": m["teams"]["home"]["name"],
                "ext": m["teams"]["away"]["name"],
                "buts_dom": buts_d,
                "buts_ext": buts_e,
                "ligue": f'{m["league"]["country"]} - {m["league"]["name"]}',
            }
        )
    return matchs


def afficher(matchs, filtre, ligues):
    filtre = filtre.strip().lower()
    affiches = 0
    ignores = 0
    avec_forces = 0
    for m in matchs:
        if filtre and filtre not in m["ligue"].lower():
            continue
        if m["statut"] not in STATUTS_TEMPS_NORMAL:
            ignores += 1  # prolongations, tirs au but, match interrompu...
            continue
        forces = chercher_forces_match(m["dom"], m["ext"], ligues)
        if forces:
            lam_dom, lam_ext = forces
            marque = " ★"
            avec_forces += 1
        else:
            lam_dom, lam_ext = BUTS_DOMICILE_90, BUTS_EXTERIEUR_90
            marque = ""
        part = part_restante(m["statut"], m["minute"])
        pd, pn, pe = probabilites(part, m["buts_dom"], m["buts_ext"], lam_dom, lam_ext)
        print(f'{m["minute"]:>3}\' {m["dom"]} {m["buts_dom"]}-{m["buts_ext"]} {m["ext"]}{marque}')
        print(
            f'      {m["dom"]}: {pourcent(pd)}   Nul: {pourcent(pn)}   '
            f'{m["ext"]}: {pourcent(pe)}   ({m["ligue"]})'
        )
        affiches += 1
    if affiches == 0:
        print("Aucun match en cours ne correspond à ce filtre.")
    if avec_forces:
        print("\n★ = force des équipes prise en compte. Sans ★: moyennes générales.")
    if ignores:
        print(f"({ignores} match(s) ignoré(s): prolongations, tirs au but ou match interrompu)")


def main():
    cle = lire_cle()
    if cle is None:
        print("Fichier 'cle_api.txt' introuvable ou vide.")
        return

    ligues = charger_forces()
    if ligues:
        print(f"Force des équipes chargée pour {len(ligues)} championnats.")
    else:
        print("Dossier 'donnees' introuvable: version simple (sans force des équipes).")

    filtre = input("Filtre par pays ou championnat (ex: Kenya), Entrée = tous: ")
    while True:
        try:
            donnees, restantes = appeler("/fixtures?live=all", cle)
        except Exception as erreur:
            print("Impossible de récupérer les matchs:", erreur)
            return
        if donnees.get("errors"):
            print("Le serveur a répondu avec une erreur:", donnees["errors"])
            return

        print()
        afficher(lire_matchs(donnees), filtre, ligues)
        if restantes is not None:
            print(f"\nRequêtes restantes aujourd'hui: {restantes}")

        reponse = input("Entrée = actualiser (1 requête), q = quitter: ")
        if reponse.strip().lower() == "q":
            break


if __name__ == "__main__":
    main()
