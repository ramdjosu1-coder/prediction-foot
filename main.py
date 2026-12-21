# Application Android (Kivy) - Prédiction foot
# Réutilise prediction.py, direct.py et telecharger_api.py sans les modifier.
# Les données (dossier "donnees"), la clé API (cle_api.txt) et les réglages
# (reglages.json) sont rangés dans le dossier privé de l'application.

import csv
import json
import os
import threading

try:  # certificats pour les connexions https sur Android
    import certifi
    os.environ.setdefault("SSL_CERT_FILE", certifi.where())
except Exception:
    pass

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.lang import Builder
from kivy.metrics import sp
from kivy.properties import DictProperty, ListProperty, NumericProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.checkbox import CheckBox
from kivy.uix.label import Label

import direct
import prediction
import telecharger_api

# ---------------------------------------------------------------------------
# Réglages, thèmes et textes
# ---------------------------------------------------------------------------

FICHIER_REGLAGES = "reglages.json"
DEFAUT = {"theme": "sombre", "taille": "moyen", "langue": "fr",
          "auto": False, "intervalle": 2, "favoris": []}
TAILLES = {"petit": 13, "moyen": 16, "grand": 20}
INTERVALLES = [1, 2, 5]  # minutes
SEUIL_QUOTA_AUTO = 5  # l'actualisation automatique s'arrête sous ce nombre de requêtes

# Pour changer les couleurs, modifiez les valeurs ci-dessous (rouge, vert, bleu, opacité de 0 à 1).
THEMES = {
    "sombre": {
        "couleur_fond": (0.08, 0.09, 0.11, 1),
        "couleur_texte": (0.94, 0.95, 0.96, 1),
        "couleur_doux": (0.60, 0.63, 0.67, 1),
        "couleur_champ": (0.16, 0.18, 0.21, 1),
        "couleur_bouton": (0.10, 0.50, 0.30, 1),
        "couleur_bouton_actif": (0.16, 0.66, 0.40, 1),
    },
    "clair": {
        "couleur_fond": (0.96, 0.97, 0.96, 1),
        "couleur_texte": (0.10, 0.11, 0.12, 1),
        "couleur_doux": (0.40, 0.43, 0.46, 1),
        "couleur_champ": (1, 1, 1, 1),
        "couleur_bouton": (0.10, 0.50, 0.30, 1),
        "couleur_bouton_actif": (0.16, 0.66, 0.40, 1),
    },
}

TR = {
    "fr": {
        "tab_match": "Match", "tab_direct": "Direct", "tab_data": "Données", "tab_settings": "Réglages",
        "ph_ligue": "Championnat", "ph_dom": "Équipe qui reçoit", "ph_ext": "Équipe qui se déplace",
        "calculer": "Calculer",
        "filtre_hint": "Filtre pays ou championnat (ex: Kenya)",
        "actualiser": "Actualiser (1 requête)",
        "cle_hint": "Clé API-Football", "enregistrer": "Enregistrer",
        "pays_hint": "Pays en anglais (Kenya, Senegal)", "afrique": "Afrique",
        "chercher": "Chercher les championnats", "telecharger": "Télécharger la sélection",
        "maj": "Mettre à jour mes championnats",
        "theme": "Thème", "theme_sombre": "Sombre", "theme_clair": "Clair",
        "taille": "Taille du texte", "taille_petit": "Petit", "taille_moyen": "Moyen", "taille_grand": "Grand",
        "langue": "Langue",
        "auto": "Actualisation automatique du direct (quand l'onglet Direct est ouvert)",
        "quota_info": "Environ {n} requêtes par heure, sur les 100 du jour. Arrêt automatique quand il en reste peu.",
        "favoris": "Championnats favoris (affichés en premier)",
        "no_data": "Aucune donnée.\nAllez dans l'onglet Données, enregistrez votre clé et téléchargez des championnats.",
        "bad_data": "Données inutilisables: {e}",
        "season_info": "Saison {s}\nMoyenne de buts: {d:.2f} à domicile, {x:.2f} à l'extérieur",
        "choose": "Choisissez un championnat et deux équipes.",
        "diff": "Il faut deux équipes différentes.",
        "goals": "Buts attendus", "win": "Victoire", "draw": "Match nul", "likely": "Score le plus probable",
        "loading": "Chargement...",
        "need_key_direct": "Enregistrez d'abord votre clé API (onglet Données).",
        "server_err": "Erreur du serveur: {e}",
        "cant": "Impossible de récupérer les matchs: {e}",
        "remaining": "Requêtes restantes aujourd'hui: {n}",
        "auto_stop": "Actualisation automatique arrêtée: presque plus de requêtes.",
        "none_live": "Aucun match en cours ne correspond à ce filtre.",
        "star_note": "* = force des équipes prise en compte. Sans *: moyennes générales.",
        "ignored": "({n} match(s) ignoré(s): prolongations, tirs au but ou interruption)",
        "fav_tag": "[favori]",
        "key_saved": "Clé enregistrée.", "key_empty": "Clé vide.",
        "need_key": "Enregistrez d'abord votre clé.", "need_country": "Indiquez au moins un pays.",
        "searching": "Recherche: {p}...", "srv_line": "  erreur du serveur: {e}",
        "no_league": "  aucun championnat trouvé",
        "quota_low": "Presque plus de requêtes aujourd'hui: reprenez demain.",
        "plan": "Offre insuffisante: {e}", "found_n": "{n} championnat(s) trouvé(s).",
        "downloading": "Téléchargement: {x}...", "n_matches": "  {n} matchs enregistrés.",
        "no_match": "  aucun match terminé trouvé.", "added_n": "{n} championnat(s) ajouté(s).",
        "nothing_dl": "Rien à télécharger (clé manquante ou aucune case cochée).",
        "already": "  [déjà téléchargé]", "error": "Erreur: {e}",
        "upd_none": "Aucun championnat téléchargé à mettre à jour.",
        "upd_start": "Mise à jour: {n} requêtes au plus.",
        "upd_missing": "  {x}: introuvable parmi les championnats actuels, ignoré.",
        "upd_done": "{n} championnat(s) mis à jour.",
    },
    "en": {
        "tab_match": "Match", "tab_direct": "Live", "tab_data": "Data", "tab_settings": "Settings",
        "ph_ligue": "League", "ph_dom": "Home team", "ph_ext": "Away team",
        "calculer": "Calculate",
        "filtre_hint": "Filter by country or league (e.g. Kenya)",
        "actualiser": "Refresh (1 request)",
        "cle_hint": "API-Football key", "enregistrer": "Save",
        "pays_hint": "Countries (Kenya, Senegal)", "afrique": "Africa",
        "chercher": "Find leagues", "telecharger": "Download selection",
        "maj": "Update my leagues",
        "theme": "Theme", "theme_sombre": "Dark", "theme_clair": "Light",
        "taille": "Text size", "taille_petit": "Small", "taille_moyen": "Medium", "taille_grand": "Large",
        "langue": "Language",
        "auto": "Automatic live refresh (while the Live tab is open)",
        "quota_info": "About {n} requests per hour, out of 100 per day. Stops automatically when few are left.",
        "favoris": "Favorite leagues (shown first)",
        "no_data": "No data.\nGo to the Data tab, save your key and download some leagues.",
        "bad_data": "Unusable data: {e}",
        "season_info": "Season {s}\nAverage goals: {d:.2f} at home, {x:.2f} away",
        "choose": "Choose a league and two teams.",
        "diff": "Please choose two different teams.",
        "goals": "Expected goals", "win": "Win", "draw": "Draw", "likely": "Most likely score",
        "loading": "Loading...",
        "need_key_direct": "Save your API key first (Data tab).",
        "server_err": "Server error: {e}",
        "cant": "Could not fetch matches: {e}",
        "remaining": "Requests left today: {n}",
        "auto_stop": "Automatic refresh stopped: almost no requests left.",
        "none_live": "No live match matches this filter.",
        "star_note": "* = team strength used. Without *: general averages.",
        "ignored": "({n} match(es) skipped: extra time, penalties or interrupted)",
        "fav_tag": "[fav]",
        "key_saved": "Key saved.", "key_empty": "Empty key.",
        "need_key": "Save your key first.", "need_country": "Enter at least one country.",
        "searching": "Searching: {p}...", "srv_line": "  server error: {e}",
        "no_league": "  no league found",
        "quota_low": "Almost no requests left today: try again tomorrow.",
        "plan": "Plan not sufficient: {e}", "found_n": "{n} league(s) found.",
        "downloading": "Downloading: {x}...", "n_matches": "  {n} matches saved.",
        "no_match": "  no finished match found.", "added_n": "{n} league(s) added.",
        "nothing_dl": "Nothing to download (missing key or nothing ticked).",
        "already": "  [already downloaded]", "error": "Error: {e}",
        "upd_none": "No downloaded league to update.",
        "upd_start": "Update: at most {n} requests.",
        "upd_missing": "  {x}: not among current leagues, skipped.",
        "upd_done": "{n} league(s) updated.",
    },
}


def lire_reglages():
    r = dict(DEFAUT)
    try:
        with open(FICHIER_REGLAGES, encoding="utf-8") as f:
            lus = json.load(f)
        for cle in DEFAUT:
            if cle in lus and type(lus[cle]) is type(DEFAUT[cle]):
                r[cle] = lus[cle]
    except (OSError, ValueError):
        pass
    if r["theme"] not in THEMES or r["taille"] not in TAILLES or r["langue"] not in TR:
        r = dict(DEFAUT)
    if r["intervalle"] not in INTERVALLES:
        r["intervalle"] = DEFAUT["intervalle"]
    return r


def ecrire_reglages(r):
    try:
        with open(FICHIER_REGLAGES, "w", encoding="utf-8") as f:
            json.dump(r, f, ensure_ascii=False, indent=1)
    except OSError:
        pass


def pays_telecharges():
    """{numéro de championnat: pays} pour les fichiers A<numéro>.csv déjà téléchargés."""
    resultat = {}
    if not os.path.isdir(telecharger_api.DOSSIER):
        return resultat
    for nom in os.listdir(telecharger_api.DOSSIER):
        if nom.startswith("A") and nom.lower().endswith(".csv") and nom[1:-4].isdigit():
            try:
                with open(os.path.join(telecharger_api.DOSSIER, nom), encoding="utf-8") as f:
                    ligne = next(csv.DictReader(f), None)
            except OSError:
                continue
            if ligne and ligne.get("Country"):
                resultat[int(nom[1:-4])] = ligne["Country"]
    return resultat


def trouver_match(dom, ext, ligues):
    """(code du championnat, (buts attendus dom, buts attendus ext)) ou (None, None)."""
    for code, d in ligues.items():
        nd = direct.trouver_equipe(dom, d["noms"])
        ne = direct.trouver_equipe(ext, d["noms"])
        if nd and ne and nd != ne:
            f = d["forces"]
            return code, (f[nd]["attaque"] * f[ne]["defense"] * d["moy_dom"],
                          f[ne]["attaque"] * f[nd]["defense"] * d["moy_ext"])
    return None, None


def texte_direct(matchs, filtre, ligues, favoris, tr):
    """Même calcul que direct.afficher, mais retourne le texte; les favoris passent en premier."""
    filtre = filtre.strip().lower()
    blocs, ignores, avec_forces = [], 0, 0
    for m in matchs:
        if filtre and filtre not in m["ligue"].lower():
            continue
        if m["statut"] not in direct.STATUTS_TEMPS_NORMAL:
            ignores += 1
            continue
        code, forces = trouver_match(m["dom"], m["ext"], ligues)
        if forces:
            lam_dom, lam_ext = forces
            marque = " *"
            avec_forces += 1
        else:
            lam_dom, lam_ext = direct.BUTS_DOMICILE_90, direct.BUTS_EXTERIEUR_90
            marque = ""
        favori = code is not None and code in favoris
        part = direct.part_restante(m["statut"], m["minute"])
        pd, pn, pe = direct.probabilites(part, m["buts_dom"], m["buts_ext"], lam_dom, lam_ext)
        etiquette = (" " + tr["fav_tag"]) if favori else ""
        bloc = (
            f'{m["minute"]}\' {m["dom"]} {m["buts_dom"]}-{m["buts_ext"]} {m["ext"]}{marque}{etiquette}\n'
            f'    {m["dom"]}: {direct.pourcent(pd)}   {tr["draw"]}: {direct.pourcent(pn)}   '
            f'{m["ext"]}: {direct.pourcent(pe)}   ({m["ligue"]})\n'
        )
        blocs.append((not favori, bloc))
    blocs.sort(key=lambda b: b[0])  # tri stable: favoris d'abord
    lignes = [b[1] for b in blocs] or [tr["none_live"]]
    if avec_forces:
        lignes.append(tr["star_note"])
    if ignores:
        lignes.append(tr["ignored"].format(n=ignores))
    return "\n".join(lignes)


# ---------------------------------------------------------------------------
# Interface
# ---------------------------------------------------------------------------

KV = """
#:import dp kivy.metrics.dp
#:import ButtonBehavior kivy.uix.behaviors.ButtonBehavior

<Label>:
    color: (1, 1, 1, 1) if isinstance(self, ButtonBehavior) else app.couleur_texte
    font_size: app.taille

<Etiquette@Label>:
    size_hint_y: None
    height: self.texture_size[1] + dp(6)
    text_size: self.width, None
    halign: 'left'
    valign: 'middle'

<Doux@Label>:
    size_hint_y: None
    height: self.texture_size[1] + dp(6)
    text_size: self.width, None
    halign: 'left'
    color: app.couleur_doux
    font_size: app.taille * 0.8

<Button>:
    color: 1, 1, 1, 1
    background_normal: ''
    background_down: ''
    background_color: app.couleur_bouton if self.state == 'normal' else app.couleur_bouton_actif

<TabbedPanelHeader>:
    color: 1, 1, 1, 1
    font_size: app.taille * 0.85
    background_normal: ''
    background_down: ''
    background_color: app.couleur_bouton if self.state == 'normal' else app.couleur_bouton_actif

<SpinnerOption>:
    color: 1, 1, 1, 1
    background_normal: ''
    background_down: ''
    background_color: app.couleur_bouton if self.state == 'normal' else app.couleur_bouton_actif
    size_hint_y: None
    height: dp(46)

<TextInput>:
    font_size: app.taille
    background_normal: ''
    background_active: ''
    background_color: app.couleur_champ
    foreground_color: app.couleur_texte
    hint_text_color: app.couleur_doux
    cursor_color: app.couleur_texte
    padding: dp(10), dp(10)

<CheckBox>:
    color: app.couleur_texte

<Controle@Spinner>:
    size_hint_y: None
    height: dp(48)

<Racine>:
    canvas.before:
        Color:
            rgba: app.couleur_fond
        Rectangle:
            pos: self.pos
            size: self.size
    TabbedPanel:
        id: tp
        do_default_tab: False
        tab_width: self.width / 4
        tab_height: dp(44)
        background_image: ''
        background_color: app.couleur_fond

        TabbedPanelItem:
            id: tab_match
            text: app.tr['tab_match']
            BoxLayout:
                orientation: 'vertical'
                padding: dp(10)
                spacing: dp(8)
                Controle:
                    id: sp_ligue
                    on_text: root.choisir_ligue(self.text)
                Controle:
                    id: sp_dom
                Controle:
                    id: sp_ext
                Button:
                    text: app.tr['calculer']
                    size_hint_y: None
                    height: dp(48)
                    on_release: root.calculer()
                ScrollView:
                    Label:
                        id: res
                        markup: True
                        size_hint_y: None
                        height: max(self.texture_size[1], dp(40))
                        text_size: self.width, None
                        halign: 'left'
                        valign: 'top'

        TabbedPanelItem:
            id: tab_direct
            text: app.tr['tab_direct']
            BoxLayout:
                orientation: 'vertical'
                padding: dp(10)
                spacing: dp(8)
                TextInput:
                    id: filtre
                    hint_text: app.tr['filtre_hint']
                    multiline: False
                    size_hint_y: None
                    height: dp(46)
                Button:
                    id: bt_direct
                    text: app.tr['actualiser']
                    size_hint_y: None
                    height: dp(48)
                    on_release: root.actualiser_direct()
                ScrollView:
                    Label:
                        id: res_direct
                        size_hint_y: None
                        height: max(self.texture_size[1], dp(40))
                        text_size: self.width, None
                        halign: 'left'
                        valign: 'top'

        TabbedPanelItem:
            id: tab_data
            text: app.tr['tab_data']
            BoxLayout:
                orientation: 'vertical'
                padding: dp(10)
                spacing: dp(6)
                BoxLayout:
                    size_hint_y: None
                    height: dp(46)
                    spacing: dp(6)
                    TextInput:
                        id: cle
                        hint_text: app.tr['cle_hint']
                        multiline: False
                        password: True
                    Button:
                        text: app.tr['enregistrer']
                        size_hint_x: None
                        width: dp(110)
                        on_release: root.enregistrer_cle()
                BoxLayout:
                    size_hint_y: None
                    height: dp(46)
                    spacing: dp(6)
                    TextInput:
                        id: pays
                        hint_text: app.tr['pays_hint']
                        multiline: False
                    Button:
                        text: app.tr['afrique']
                        size_hint_x: None
                        width: dp(90)
                        on_release: root.remplir_afrique()
                BoxLayout:
                    size_hint_y: None
                    height: dp(46)
                    spacing: dp(6)
                    Button:
                        text: app.tr['chercher']
                        on_release: root.chercher()
                    Button:
                        text: app.tr['maj']
                        on_release: root.mettre_a_jour()
                ScrollView:
                    BoxLayout:
                        id: liste
                        orientation: 'vertical'
                        size_hint_y: None
                        height: self.minimum_height
                Button:
                    text: app.tr['telecharger']
                    size_hint_y: None
                    height: dp(46)
                    on_release: root.telecharger()
                ScrollView:
                    size_hint_y: None
                    height: dp(110)
                    Label:
                        id: journal
                        size_hint_y: None
                        height: max(self.texture_size[1], dp(40))
                        text_size: self.width, None
                        halign: 'left'
                        valign: 'top'
                        font_size: app.taille * 0.85

        TabbedPanelItem:
            id: tab_reglages
            text: app.tr['tab_settings']
            ScrollView:
                BoxLayout:
                    orientation: 'vertical'
                    size_hint_y: None
                    height: self.minimum_height
                    padding: dp(10)
                    spacing: dp(8)
                    Etiquette:
                        text: app.tr['theme']
                    Controle:
                        id: sp_theme
                        on_text: root.changer_theme(self.text)
                    Etiquette:
                        text: app.tr['taille']
                    Controle:
                        id: sp_taille
                        on_text: root.changer_taille(self.text)
                    Etiquette:
                        text: app.tr['langue']
                    Controle:
                        id: sp_langue
                        values: ['Français', 'English']
                        on_text: root.changer_langue(self.text)
                    Etiquette:
                        text: app.tr['auto']
                    BoxLayout:
                        size_hint_y: None
                        height: dp(48)
                        spacing: dp(10)
                        Switch:
                            id: sw_auto
                            size_hint_x: None
                            width: dp(90)
                            on_active: root.changer_auto(self.active)
                        Controle:
                            id: sp_interv
                            on_text: root.changer_intervalle(self.text)
                    Doux:
                        id: lb_quota
                    Etiquette:
                        text: app.tr['favoris']
                    BoxLayout:
                        id: liste_favoris
                        orientation: 'vertical'
                        size_hint_y: None
                        height: self.minimum_height
"""


class Racine(BoxLayout):
    def __init__(self, **kw):
        super().__init__(**kw)
        self.app = App.get_running_app()
        self.ligues = {}
        self.noms_vers_code = {}
        self.courant = None
        self.forces_direct = None
        self.trouvees = []
        self.cases = []
        self.evt_auto = None
        self.pret = False
        self.ids.sp_ligue.text = self.t("ph_ligue")
        self.ids.sp_dom.text = self.t("ph_dom")
        self.ids.sp_ext.text = self.t("ph_ext")
        self.synchroniser_reglages()
        self.recharger()
        cle = telecharger_api.lire_cle()
        if cle:
            self.ids.cle.text = cle
        self.pret = True
        self.programmer_auto()

    # ----- outils -----
    @property
    def r(self):
        return self.app.reglages

    def t(self, cle, **kw):
        texte = self.app.tr[cle]
        return texte.format(**kw) if kw else texte

    def journal(self, texte):
        def maj(dt):
            lignes = (self.ids.journal.text + texte + "\n").splitlines()[-40:]
            self.ids.journal.text = "\n".join(lignes) + "\n"
        Clock.schedule_once(maj, 0)

    def en_arriere_plan(self, fonction):
        def tache():
            try:
                fonction()
            except Exception as erreur:
                self.journal(self.t("error", e=erreur))
        threading.Thread(target=tache, daemon=True).start()

    # ----- réglages -----
    def cle_depuis_texte(self, texte, cles, prefixe):
        for c in cles:
            if self.app.tr[prefixe + c] == texte:
                return c
        return None

    def synchroniser_reglages(self):
        """Met les contrôles de l'onglet Réglages et les textes à jour."""
        ids, tr = self.ids, self.app.tr
        ids.sp_theme.values = [tr["theme_" + c] for c in THEMES]
        ids.sp_theme.text = tr["theme_" + self.r["theme"]]
        ids.sp_taille.values = [tr["taille_" + c] for c in TAILLES]
        ids.sp_taille.text = tr["taille_" + self.r["taille"]]
        ids.sp_langue.text = "Français" if self.r["langue"] == "fr" else "English"
        ids.sp_interv.values = [f"{m} min" for m in INTERVALLES]
        ids.sp_interv.text = f"{self.r['intervalle']} min"
        ids.sw_auto.active = self.r["auto"]
        self.maj_info_quota()

    def maj_info_quota(self):
        if self.r["auto"]:
            self.ids.lb_quota.text = self.t("quota_info", n=60 // self.r["intervalle"])
        else:
            self.ids.lb_quota.text = ""

    def changer_theme(self, texte):
        c = self.cle_depuis_texte(texte, THEMES, "theme_")
        if self.pret and c and c != self.r["theme"]:
            self.r["theme"] = c
            ecrire_reglages(self.r)
            self.app.appliquer_reglages()

    def changer_taille(self, texte):
        c = self.cle_depuis_texte(texte, TAILLES, "taille_")
        if self.pret and c and c != self.r["taille"]:
            self.r["taille"] = c
            ecrire_reglages(self.r)
            self.app.appliquer_reglages()

    def changer_langue(self, texte):
        c = {"Français": "fr", "English": "en"}.get(texte)
        if not (self.pret and c and c != self.r["langue"]):
            return
        anciens = {cle: set(TR[l][cle] for l in TR) for cle in ("ph_ligue", "ph_dom", "ph_ext")}
        self.r["langue"] = c
        ecrire_reglages(self.r)
        self.app.appliquer_reglages()
        self.pret = False  # évite que les changements de texte relancent les réglages
        self.synchroniser_reglages()
        self.pret = True
        for sp_id, cle in (("sp_ligue", "ph_ligue"), ("sp_dom", "ph_dom"), ("sp_ext", "ph_ext")):
            spinner = self.ids[sp_id]
            if spinner.text in anciens[cle]:
                spinner.text = self.app.tr[cle]
        if not self.ligues:
            self.ids.res.text = self.t("no_data")

    def changer_auto(self, actif):
        if self.pret and actif != self.r["auto"]:
            self.r["auto"] = actif
            ecrire_reglages(self.r)
            self.programmer_auto()

    def changer_intervalle(self, texte):
        try:
            minutes = int(texte.split()[0])
        except (ValueError, IndexError):
            return
        if self.pret and minutes in INTERVALLES and minutes != self.r["intervalle"]:
            self.r["intervalle"] = minutes
            ecrire_reglages(self.r)
            self.programmer_auto()

    def programmer_auto(self):
        if self.evt_auto is not None:
            self.evt_auto.cancel()
            self.evt_auto = None
        if self.r["auto"]:
            self.evt_auto = Clock.schedule_interval(self.tick_auto, self.r["intervalle"] * 60)
        self.maj_info_quota()

    def tick_auto(self, dt):
        if self.ids.tp.current_tab is self.ids.tab_direct and not self.ids.bt_direct.disabled:
            self.actualiser_direct()

    def basculer_favori(self, code, actif):
        favoris = [c for c in self.r["favoris"] if c != code]
        if actif:
            favoris.append(code)
        self.r["favoris"] = favoris
        ecrire_reglages(self.r)
        self.maj_liste_ligues()

    # ----- onglet Match -----
    def recharger(self):
        prediction.charger_noms()
        self.ligues = dict(prediction.charger_ligues())
        self.forces_direct = None  # à recalculer
        self.maj_liste_ligues()
        self.construire_favoris()
        if not self.ligues:
            self.ids.res.text = self.t("no_data")

    def maj_liste_ligues(self):
        fav = set(self.r["favoris"])
        codes = sorted(self.ligues, key=lambda c: (c not in fav, prediction.NOMS.get(c, c)))
        self.noms_vers_code = {}
        for code in codes:
            nom = prediction.NOMS.get(code, code)
            if nom in self.noms_vers_code:
                nom = f"{nom} ({code})"
            self.noms_vers_code[nom] = code
        self.ids.sp_ligue.values = list(self.noms_vers_code)

    def construire_favoris(self):
        self.ids.liste_favoris.clear_widgets()
        fav = set(self.r["favoris"])
        for nom, code in sorted(self.noms_vers_code.items(), key=lambda x: x[0].lower()):
            ligne = BoxLayout(size_hint_y=None, height=48)
            case = CheckBox(active=code in fav, size_hint_x=None, width=48)
            case.bind(active=lambda w, v, c=code: self.basculer_favori(c, v))
            etiquette = Label(text=nom, halign="left", valign="middle")
            etiquette.bind(size=lambda w, s: setattr(w, "text_size", s))
            ligne.add_widget(case)
            ligne.add_widget(etiquette)
            self.ids.liste_favoris.add_widget(ligne)

    def choisir_ligue(self, nom):
        code = self.noms_vers_code.get(nom)
        if not code:
            return
        try:
            saison, moy_dom, moy_ext, forces = prediction.calculer_forces(self.ligues[code])
        except Exception as erreur:
            self.ids.res.text = self.t("bad_data", e=erreur)
            return
        self.courant = (moy_dom, moy_ext, forces)
        equipes = sorted(forces)
        self.ids.sp_dom.values = equipes
        self.ids.sp_ext.values = equipes
        self.ids.sp_dom.text = self.t("ph_dom")
        self.ids.sp_ext.text = self.t("ph_ext")
        self.ids.res.text = self.t("season_info", s=saison, d=moy_dom, x=moy_ext)

    def calculer(self):
        dom, ext = self.ids.sp_dom.text, self.ids.sp_ext.text
        if not self.courant or dom not in self.ids.sp_dom.values or ext not in self.ids.sp_ext.values:
            self.ids.res.text = self.t("choose")
            return
        if dom == ext:
            self.ids.res.text = self.t("diff")
            return
        moy_dom, moy_ext, forces = self.courant
        bd, be, vd, n, ve, score = prediction.predire(dom, ext, moy_dom, moy_ext, forces)
        self.ids.res.text = (
            f"[b]{dom} - {ext}[/b]\n"
            f"{self.t('goals')}: {bd:.1f} - {be:.1f}\n"
            f"{self.t('win')} {dom}: {vd * 100:.0f} %\n"
            f"{self.t('draw')}: {n * 100:.0f} %\n"
            f"{self.t('win')} {ext}: {ve * 100:.0f} %\n"
            f"{self.t('likely')}: {score[0]}-{score[1]}"
        )

    # ----- onglet Direct -----
    def actualiser_direct(self):
        cle = telecharger_api.lire_cle()
        if not cle:
            self.ids.res_direct.text = self.t("need_key_direct")
            return
        self.ids.bt_direct.disabled = True
        self.ids.res_direct.text = self.t("loading")
        filtre = self.ids.filtre.text
        favoris = set(self.r["favoris"])
        tr = dict(self.app.tr)

        def tache():
            restantes = None
            try:
                if self.forces_direct is None:
                    self.forces_direct = direct.charger_forces()
                donnees, restantes = direct.appeler("/fixtures?live=all", cle)
                if donnees.get("errors"):
                    texte = tr["server_err"].format(e=donnees["errors"])
                else:
                    texte = texte_direct(direct.lire_matchs(donnees), filtre,
                                         self.forces_direct, favoris, tr)
                    if restantes is not None:
                        texte += "\n\n" + tr["remaining"].format(n=restantes)
            except Exception as erreur:
                texte = tr["cant"].format(e=erreur)
            Clock.schedule_once(lambda dt: self.fin_direct(texte, restantes), 0)

        threading.Thread(target=tache, daemon=True).start()

    def fin_direct(self, texte, restantes):
        self.ids.res_direct.text = texte
        self.ids.bt_direct.disabled = False
        if (self.r["auto"] and restantes is not None and str(restantes).isdigit()
                and int(restantes) < SEUIL_QUOTA_AUTO):
            self.ids.sw_auto.active = False  # arrête l'actualisation automatique
            self.changer_auto(False)
            self.ids.res_direct.text += "\n" + self.t("auto_stop")

    # ----- onglet Données -----
    def enregistrer_cle(self):
        cle = self.ids.cle.text.strip()
        if not cle:
            self.journal(self.t("key_empty"))
            return
        with open(telecharger_api.FICHIERS_CLE[0], "w", encoding="utf-8") as f:
            f.write(cle)
        self.journal(self.t("key_saved"))

    def remplir_afrique(self):
        self.ids.pays.text = ", ".join(p.replace("-", " ") for p in telecharger_api.PAYS_AFRIQUE)

    def chercher(self):
        cle = telecharger_api.lire_cle()
        if not cle:
            self.journal(self.t("need_key"))
            return
        pays_liste = [p.strip().replace(" ", "-") for p in self.ids.pays.text.split(",") if p.strip()]
        if not pays_liste:
            self.journal(self.t("need_country"))
            return

        def tache():
            toutes = []
            try:
                for pays in pays_liste:
                    self.journal(self.t("searching", p=pays))
                    ligues, donnees, restantes = telecharger_api.chercher_ligues(pays, cle)
                    erreurs = telecharger_api.texte_erreurs(donnees)
                    if erreurs:
                        self.journal(self.t("srv_line", e=erreurs))
                    elif not ligues:
                        self.journal(self.t("no_league"))
                    toutes.extend(ligues)
                    if telecharger_api.quota_bas(restantes):
                        self.journal(self.t("quota_low"))
                        break
            except telecharger_api.PlanInsuffisant as erreur:
                self.journal(self.t("plan", e=erreur))
            Clock.schedule_once(lambda dt: self.afficher_liste(toutes), 0)
            self.journal(self.t("found_n", n=len(toutes)))

        self.en_arriere_plan(tache)

    def afficher_liste(self, toutes):
        self.trouvees = toutes
        self.cases = []
        self.ids.liste.clear_widgets()
        for l in toutes:
            deja = os.path.exists(telecharger_api.nom_fichier(l))
            ligne = BoxLayout(size_hint_y=None, height=48)
            case = CheckBox(active=not deja, size_hint_x=None, width=48)
            etiquette = Label(
                text=f"{l['pays']} - {l['nom']}" + (self.t("already") if deja else ""),
                halign="left", valign="middle",
            )
            etiquette.bind(size=lambda w, s: setattr(w, "text_size", s))
            ligne.add_widget(case)
            ligne.add_widget(etiquette)
            self.ids.liste.add_widget(ligne)
            self.cases.append((case, l))

    def telecharger(self):
        cle = telecharger_api.lire_cle()
        choisies = [l for case, l in self.cases
                    if case.active and not os.path.exists(telecharger_api.nom_fichier(l))]
        if not cle or not choisies:
            self.journal(self.t("nothing_dl"))
            return

        def tache():
            reussis = []
            try:
                for l in choisies:
                    self.journal(self.t("downloading", x=f"{l['pays']} - {l['nom']}"))
                    nombre, restantes = telecharger_api.telecharger_ligue(l, cle)
                    if nombre:
                        self.journal(self.t("n_matches", n=nombre))
                        reussis.append(l)
                    else:
                        self.journal(self.t("no_match"))
                    if telecharger_api.quota_bas(restantes):
                        self.journal(self.t("quota_low"))
                        break
            except telecharger_api.PlanInsuffisant as erreur:
                self.journal(self.t("plan", e=erreur))
            if reussis:
                telecharger_api.enregistrer_noms(reussis)
            self.journal(self.t("added_n", n=len(reussis)))
            Clock.schedule_once(lambda dt: (self.recharger(), self.afficher_liste(self.trouvees)), 0)

        self.en_arriere_plan(tache)

    def mettre_a_jour(self):
        """Retélécharge, en un clic, tous les championnats déjà téléchargés (fichiers A<n>.csv)."""
        cle = telecharger_api.lire_cle()
        if not cle:
            self.journal(self.t("need_key"))
            return

        def tache():
            pays_par_id = pays_telecharges()
            if not pays_par_id:
                self.journal(self.t("upd_none"))
                return
            a_faire = set(pays_par_id)
            pays_liste = sorted(set(pays_par_id.values()))
            self.journal(self.t("upd_start", n=len(pays_liste) + 2 * len(a_faire)))
            reussis = []
            try:
                for pays in pays_liste:
                    self.journal(self.t("searching", p=pays))
                    ligues, donnees, restantes = telecharger_api.chercher_ligues(pays, cle)
                    erreurs = telecharger_api.texte_erreurs(donnees)
                    if erreurs:
                        self.journal(self.t("srv_line", e=erreurs))
                    stop = telecharger_api.quota_bas(restantes)
                    for l in ligues:
                        if stop or l["id"] not in a_faire:
                            continue
                        a_faire.discard(l["id"])
                        self.journal(self.t("downloading", x=f"{l['pays']} - {l['nom']}"))
                        nombre, restantes = telecharger_api.telecharger_ligue(l, cle)
                        if nombre:
                            reussis.append(l)
                        stop = telecharger_api.quota_bas(restantes)
                    if stop:
                        self.journal(self.t("quota_low"))
                        break
            except telecharger_api.PlanInsuffisant as erreur:
                self.journal(self.t("plan", e=erreur))
            if reussis:
                telecharger_api.enregistrer_noms(reussis)
            self.journal(self.t("upd_done", n=len(reussis)))
            Clock.schedule_once(lambda dt: self.recharger(), 0)

        self.en_arriere_plan(tache)


class PredictionApp(App):
    title = "Prédiction foot"
    tr = DictProperty({})
    taille = NumericProperty(16)
    couleur_fond = ListProperty((0, 0, 0, 1))
    couleur_texte = ListProperty((1, 1, 1, 1))
    couleur_doux = ListProperty((0.6, 0.6, 0.6, 1))
    couleur_champ = ListProperty((0.2, 0.2, 0.2, 1))
    couleur_bouton = ListProperty((0.1, 0.5, 0.3, 1))
    couleur_bouton_actif = ListProperty((0.2, 0.7, 0.4, 1))

    def appliquer_reglages(self):
        r = self.reglages
        self.tr = dict(TR[r["langue"]])
        self.taille = sp(TAILLES[r["taille"]])
        for nom, valeur in THEMES[r["theme"]].items():
            setattr(self, nom, list(valeur))
        Window.clearcolor = self.couleur_fond

    def build(self):
        os.chdir(self.user_data_dir)  # "donnees", "cle_api.txt" et "reglages.json" y sont rangés
        self.reglages = lire_reglages()
        self.appliquer_reglages()
        Builder.load_string(KV)
        return Racine(orientation="vertical")


if __name__ == "__main__":
    PredictionApp().run()
