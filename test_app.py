import csv, json, os, sys, tempfile, time
os.environ["KIVY_NO_ARGS"] = "1"
tmp = tempfile.mkdtemp()
os.environ["HOME"] = tmp; os.makedirs(tmp + "/.config")
from kivy.config import Config
Config.set("graphics", "width", "400"); Config.set("graphics", "height", "800")
import main
from kivy.clock import Clock

def attendre(cond, n=100):
    for _ in range(n):
        Clock.tick(); time.sleep(0.05)
        if cond(): return True
    return False

def ecrire_ligue(code, pays, nom, matchs):
    os.makedirs("donnees", exist_ok=True)
    with open(f"donnees/A{code}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["Country","League","Season","Date","Time","Home","Away","HG","AG","Res"])
        for i, (h, a, x, y) in enumerate(matchs):
            w.writerow([pays, nom, 2026, "01/0%d/2026" % (i+1), "", h, a, x, y, "H"])

app = main.PredictionApp()
racine = app.build()
app.root = racine
from kivy.core.window import Window
Window.add_widget(racine)
for _ in range(5): Clock.tick()
ecrire_ligue(99, "Kenya", "Premier League", [("Gor Mahia","Tusker",2,0),("Tusker","Gor Mahia",1,1),("Gor Mahia","Bandari",3,1),("Bandari","Tusker",0,2)])
ecrire_ligue(5, "Ghana", "Premier League", [("Kotoko","Hearts",1,0),("Hearts","Kotoko",2,2),("Kotoko","Medeama",1,1),("Medeama","Hearts",0,1)])
json.dump({"A99": "Kenya - Premier League", "A5": "Ghana - Premier League"}, open("donnees/noms_ligues.json", "w"))
racine.recharger()
# ordre alphabétique sans favoris
assert list(racine.noms_vers_code) == ["Ghana - Premier League", "Kenya - Premier League"], list(racine.noms_vers_code)
# favori: Kenya passe en premier et le réglage est enregistré
racine.basculer_favori("A99", True)
assert list(racine.noms_vers_code)[0] == "Kenya - Premier League"
assert json.load(open("reglages.json"))["favoris"] == ["A99"]

racine.ids.sp_ligue.text = "Kenya - Premier League"
racine.ids.sp_dom.text = "Gor Mahia"; racine.ids.sp_ext.text = "Tusker"
racine.calculer()
assert "Victoire Gor Mahia" in racine.ids.res.text
from kivy.base import EventLoop
for _ in range(3): EventLoop.idle()
Window.screenshot(name="/tmp/sombre.png")

# thème clair + grand texte + anglais
racine.changer_theme("Clair"); racine.changer_taille("Grand")
assert app.couleur_fond[0] > 0.9 and app.taille > main.sp(16)
racine.ids.tp.switch_to(racine.ids.tab_reglages)
Clock.tick(); Clock.tick()
for _ in range(3): EventLoop.idle()
Window.screenshot(name="/tmp/reglages.png")
racine.changer_langue("English")
assert app.tr["tab_direct"] == "Live" and racine.ids.sp_theme.text == "Light", racine.ids.sp_theme.text
assert racine.ids.sp_dom.text == "Gor Mahia"   # le choix de l'utilisateur est conservé
racine.calculer()
assert "Win Gor Mahia" in racine.ids.res.text
racine.ids.tp.switch_to(racine.ids.tab_match); Clock.tick(); Clock.tick()
for _ in range(3): EventLoop.idle()
Window.screenshot(name="/tmp/clair_en.png")
r = json.load(open("reglages.json"))
assert (r["theme"], r["taille"], r["langue"]) == ("clair", "grand", "en"), r

# direct: favoris en premier
open("cle_api.txt", "w").write("fausse")
def live(nom_d, nom_e, pays, ligue, minute, a, b):
    return {"fixture":{"status":{"short":"2H","elapsed":minute}},"goals":{"home":a,"away":b},
            "teams":{"home":{"name":nom_d},"away":{"name":nom_e}},"league":{"country":pays,"name":ligue}}
def faux(chemin, cle):
    return {"response":[live("Kotoko","Hearts","Ghana","Premier League",60,0,0),
                        live("Gor Mahia","Tusker","Kenya","Premier League",70,1,0)]}, "42"
main.direct.appeler = faux
racine.actualiser_direct()
assert attendre(lambda: "Gor Mahia" in racine.ids.res_direct.text)
texte = racine.ids.res_direct.text
print(texte)
assert texte.index("Gor Mahia 1-0") < texte.index("Kotoko 0-0") and "[fav]" in texte

# actualisation automatique: s'arrête quand il reste peu de requêtes
racine.ids.sw_auto.active = True
assert racine.evt_auto is not None and "30" in racine.ids.lb_quota.text
main.direct.appeler = lambda c, k: ({"response": []}, "3")
racine.ids.tp.switch_to(racine.ids.tab_direct)
racine.tick_auto(0)
assert attendre(lambda: not racine.r["auto"]), "auto non arrêté"
assert racine.evt_auto is None

# mise à jour en un clic (fausses réponses)
main.telecharger_api.PAUSE = 0
appels = []
def faux_api(chemin, cle):
    appels.append(chemin)
    if chemin.startswith("/leagues"):
        pays = chemin.split("country=")[1].split("&")[0]
        i = 99 if pays == "Kenya" else 5
        return {"response":[{"league":{"id":i,"name":"Premier League","type":"League"},"country":{"name":pays},
                "seasons":[{"year":2026,"current":True}]}]}, "30"
    return {"errors":[], "response":[{"fixture":{"status":{"short":"FT"},"date":"2026-05-01T10:00:00+00:00"},
            "teams":{"home":{"name":"Nouveau"},"away":{"name":"Rival"}},
            "score":{"fulltime":{"home":2,"away":2}},"goals":{"home":2,"away":2}}]}, "29"
main.telecharger_api.appeler = faux_api
racine.mettre_a_jour()
assert attendre(lambda: "league(s) updated" in racine.ids.journal.text), racine.ids.journal.text
assert len(appels) == 4, appels  # 2 pays + 1 saison par championnat (données fictives)
assert "Nouveau" in open("donnees/A99.csv", encoding="utf-8").read()
print(racine.ids.journal.text)
print("APPLI OK")
