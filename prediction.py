# Prédicteur de matchs - plusieurs championnats
# Lit les fichiers du dossier "donnees" (créé par telecharger.py et/ou
# telecharger_api.py) et calcule la probabilité de victoire de chaque équipe.
# Les noms des championnats téléchargés avec telecharger_api.py (fichiers A<numéro>.csv)
# sont lus dans donnees/noms_ligues.json.
# Aucune installation nécessaire, à part Python.

import csv
import json
import math
import os
from collections import defaultdict

DOSSIER = "donnees"

# Poids de chaque saison: la saison la plus récente compte pleinement,
# la précédente compte moitié moins. Cela évite d'exagérer les écarts.
POIDS_DERNIERE_SAISON = 1.0
POIDS_SAISON_PRECEDENTE = 0.75

# Retour vers la moyenne: chaque équipe est "mélangée" avec 4 matchs fictifs
# de niveau moyen. Une équipe qui a eu quelques gros scores est donc moins
# surestimée. Réglage choisi en testant le modèle sur 13 saisons passées.
MATCHS_FICTIFS = 4

# En début de saison, peu de matchs ont été joués et certaines équipes n'ont pas
# encore de match: si la saison en cours compte moins de la moitié des matchs de la
# précédente, on garde aussi les équipes de la saison précédente.
SEUIL_DEBUT_SAISON = 0.5

NOMS = {
    "E0": "Angleterre - Premier League", "E1": "Angleterre - Championship",
    "E2": "Angleterre - League One", "E3": "Angleterre - League Two",
    "SC0": "Écosse - Premiership", "SC1": "Écosse - Championship",
    "D1": "Allemagne - Bundesliga", "D2": "Allemagne - 2. Bundesliga",
    "I1": "Italie - Serie A", "I2": "Italie - Serie B",
    "SP1": "Espagne - La Liga", "SP2": "Espagne - Segunda División",
    "F1": "France - Ligue 1", "F2": "France - Ligue 2",
    "N1": "Pays-Bas - Eredivisie", "B1": "Belgique - Pro League",
    "P1": "Portugal - Primeira Liga", "T1": "Turquie - Süper Lig",
    "G1": "Grèce - Super League",
    "ARG": "Argentine", "AUT": "Autriche", "BRA": "Brésil", "CHN": "Chine",
    "DNK": "Danemark", "FIN": "Finlande", "IRL": "Irlande", "JPN": "Japon",
    "MEX": "Mexique", "NOR": "Norvège - Eliteserien", "POL": "Pologne",
    "ROU": "Roumanie", "RUS": "Russie", "SWE": "Suède", "SWZ": "Suisse",
    "USA": "États-Unis - MLS",
}


def charger_noms():
    """Ajoute à NOMS les championnats de donnees/noms_ligues.json (telecharger_api.py)."""
    chemin = os.path.join(DOSSIER, "noms_ligues.json")
    try:
        with open(chemin, encoding="utf-8") as f:
            noms = json.load(f)
    except (OSError, ValueError):
        return
    if isinstance(noms, dict):
        NOMS.update({str(code): str(nom) for code, nom in noms.items()})


def entier(texte):
    """Transforme un texte en nombre de buts, ou None si ce n'est pas possible."""
    try:
        return int(float(texte))
    except (TypeError, ValueError):
        return None


def lire_fichier(chemin, saison_du_nom):
    """Lit un fichier CSV (les deux formats du site) et retourne la liste des matchs."""
    matchs = []
    with open(chemin, encoding="utf-8-sig", errors="replace", newline="") as f:
        for ligne in csv.DictReader(f):
            dom = ligne.get("HomeTeam") or ligne.get("Home")
            ext = ligne.get("AwayTeam") or ligne.get("Away")
            buts_dom = entier(ligne.get("FTHG") or ligne.get("HG"))
            buts_ext = entier(ligne.get("FTAG") or ligne.get("AG"))
            if not dom or not ext or buts_dom is None or buts_ext is None:
                continue  # match sans score: on l'ignore
            saison = saison_du_nom or ligne.get("Season") or "0"
            matchs.append((saison, dom, ext, buts_dom, buts_ext))
    return matchs


def charger_ligues():
    """Retourne {code du championnat: liste de matchs} pour tous les fichiers trouvés."""
    ligues = defaultdict(list)
    if not os.path.isdir(DOSSIER):
        return ligues
    for nom in sorted(os.listdir(DOSSIER)):
        if not nom.lower().endswith(".csv"):
            continue
        base = nom[:-4]
        if "_" in base:  # exemple: E0_2627 -> championnat E0, saison 2627
            code, saison = base.split("_", 1)
        else:  # exemple: NOR -> la saison est dans une colonne du fichier
            code, saison = base, None
        ligues[code].extend(lire_fichier(os.path.join(DOSSIER, nom), saison))
    return ligues


def cle_saison(saison):
    """Permet de trier les saisons: '2026', '2025/2026' et '2627' fonctionnent."""
    try:
        return int(str(saison)[:4])
    except ValueError:
        return 0


def calculer_forces(matchs):
    """Calcule la force d'attaque et de défense de chaque équipe de la dernière saison."""
    saisons = sorted({m[0] for m in matchs}, key=cle_saison)
    poids = {saisons[-1]: POIDS_DERNIERE_SAISON}
    if len(saisons) > 1:
        poids[saisons[-2]] = POIDS_SAISON_PRECEDENTE

    total = somme_dom = somme_ext = 0.0
    # Pour chaque équipe: [buts marqués, buts encaissés, poids total]
    dom_stats = defaultdict(lambda: [0.0, 0.0, 0.0])
    ext_stats = defaultdict(lambda: [0.0, 0.0, 0.0])
    equipes_actuelles = set()
    equipes_precedentes = set()
    nb_matchs = defaultdict(int)

    for saison, dom, ext, bd, be in matchs:
        if saison not in poids:
            continue
        w = poids[saison]
        nb_matchs[saison] += 1
        total += w
        somme_dom += w * bd
        somme_ext += w * be
        d = dom_stats[dom]
        d[0] += w * bd
        d[1] += w * be
        d[2] += w
        e = ext_stats[ext]
        e[0] += w * be
        e[1] += w * bd
        e[2] += w
        if saison == saisons[-1]:
            equipes_actuelles.update([dom, ext])
        else:
            equipes_precedentes.update([dom, ext])

    if len(saisons) > 1 and nb_matchs[saisons[-1]] < SEUIL_DEBUT_SAISON * nb_matchs[saisons[-2]]:
        equipes_actuelles |= equipes_precedentes  # début de saison

    moy_dom = somme_dom / total
    moy_ext = somme_ext / total

    k = MATCHS_FICTIFS
    forces = {}
    for equipe in equipes_actuelles:
        d, e = dom_stats[equipe], ext_stats[equipe]
        attaque_dom = ((d[0] + k * moy_dom) / (d[2] + k)) / moy_dom
        defense_dom = ((d[1] + k * moy_ext) / (d[2] + k)) / moy_ext
        attaque_ext = ((e[0] + k * moy_ext) / (e[2] + k)) / moy_ext
        defense_ext = ((e[1] + k * moy_dom) / (e[2] + k)) / moy_dom
        forces[equipe] = {
            "attaque": (attaque_dom + attaque_ext) / 2,
            "defense": (defense_dom + defense_ext) / 2,
        }
    return saisons[-1], moy_dom, moy_ext, forces


def poisson(moyenne, k):
    """Probabilité de marquer exactement k buts."""
    return math.exp(-moyenne) * moyenne**k / math.factorial(k)


def predire(equipe_dom, equipe_ext, moy_dom, moy_ext, forces):
    """Retourne les buts attendus, les probabilités 1 / N / 2 et le score le plus probable."""
    buts_dom = forces[equipe_dom]["attaque"] * forces[equipe_ext]["defense"] * moy_dom
    buts_ext = forces[equipe_ext]["attaque"] * forces[equipe_dom]["defense"] * moy_ext

    victoire_dom = nul = victoire_ext = 0.0
    meilleur_score, meilleure_proba = (0, 0), 0.0
    for i in range(11):
        for j in range(11):
            p = poisson(buts_dom, i) * poisson(buts_ext, j)
            if i > j:
                victoire_dom += p
            elif i == j:
                nul += p
            else:
                victoire_ext += p
            if p > meilleure_proba:
                meilleur_score, meilleure_proba = (i, j), p
    return buts_dom, buts_ext, victoire_dom, nul, victoire_ext, meilleur_score


def choisir_ligue(codes):
    """Affiche la liste des championnats et demande un numéro."""
    print("Championnats disponibles:")
    for i, code in enumerate(codes, start=1):
        print(f"  {i:2d}. {NOMS.get(code, code)}")
    while True:
        choix = input("Numéro du championnat: ").strip()
        if choix.isdigit() and 1 <= int(choix) <= len(codes):
            return codes[int(choix) - 1]
        print("  Numéro invalide.")


def choisir_equipe(question, equipes):
    """Demande un nom d'équipe (une partie du nom suffit)."""
    while True:
        saisie = input(question).strip().lower()
        trouvees = [e for e in equipes if saisie and saisie in e.lower()]
        if len(trouvees) == 1:
            return trouvees[0]
        if len(trouvees) > 1:
            print("  Plusieurs équipes correspondent:", ", ".join(trouvees))
        else:
            print("  Équipe introuvable. Équipes possibles:", ", ".join(equipes))


def main():
    charger_noms()
    ligues = charger_ligues()
    if not ligues:
        print(f"Aucun fichier trouvé dans le dossier '{DOSSIER}'.")
        print("Lancez d'abord: python telecharger.py ou python telecharger_api.py")
        return

    codes = sorted(ligues, key=lambda c: NOMS.get(c, c))
    while True:
        print()
        code = choisir_ligue(codes)
        saison, moy_dom, moy_ext, forces = calculer_forces(ligues[code])
        equipes = sorted(forces)
        print(f"\n{NOMS.get(code, code)} - saison {saison}")
        print(f"Moyenne de buts: {moy_dom:.2f} à domicile, {moy_ext:.2f} à l'extérieur")
        print("Équipes:", ", ".join(equipes), "\n")

        dom = choisir_equipe("Équipe qui reçoit: ", equipes)
        ext = choisir_equipe("Équipe qui se déplace: ", equipes)
        if dom == ext:
            print("  Il faut deux équipes différentes.")
            continue

        bd, be, vd, n, ve, score = predire(dom, ext, moy_dom, moy_ext, forces)
        print(f"\n{dom} - {ext}")
        print(f"Buts attendus: {bd:.1f} - {be:.1f}")
        print(f"Victoire {dom}: {vd * 100:.0f} %")
        print(f"Match nul: {n * 100:.0f} %")
        print(f"Victoire {ext}: {ve * 100:.0f} %")
        print(f"Score le plus probable: {score[0]}-{score[1]}\n")

        if input("Un autre match ? (o/n) ").strip().lower() != "o":
            break


if __name__ == "__main__":
    main()
