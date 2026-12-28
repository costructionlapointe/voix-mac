"""Essai sur un vrai Mac : voix, IA, lecture de l'écran, clavier et clics.

    .venv/bin/python -m tests.essai_mac
"""
import signal
import subprocess
import sys
import tempfile
import time
import traceback
import wave

import numpy as np

from voixmac import cerveau, mac, voix

resultats = []


def trop_long(*_):
    raise TimeoutError("trop long")


def essai(nom):
    def deco(f):
        debut = time.time()
        signal.signal(signal.SIGALRM, trop_long)
        signal.alarm(240)
        try:
            detail, ok = f(), True
        except Exception as e:
            traceback.print_exc()
            detail, ok = repr(e), False
        signal.alarm(0)
        resultats.append(ok)
        print(f"{'OK   ' if ok else 'ÉCHEC'} {nom} ({time.time() - debut:.1f} s) : {detail}",
              flush=True)
        return f
    return deco


def parler(texte, indice=voix.INDICE):
    """Fait dire le texte par la voix du Mac et le retranscrit."""
    f = tempfile.mktemp(suffix=".wav")
    base = ["say", "-o", f, "--data-format=LEI16@16000"]
    if subprocess.run([*base, "-v", "Amélie", texte]).returncode:
        subprocess.run([*base, "-v", "Thomas", texte], check=True)
    with wave.open(f) as w:
        son = np.frombuffer(w.readframes(w.getnframes()), np.int16)
    return voix.transcrire(son.astype(np.float32) / 32768, indice)


@essai("permission Accessibilité")
def _():
    assert mac.permission_ok(), "accès refusé"
    return "accordée"


@essai("chargement de la voix")
def _():
    voix.charger()
    return "chargée"


for phrase, attendu in [("Ouvre Safari.", ("ouvrir_app", "Safari")),
                        ("Descends.", ("defiler", "bas")),
                        ("Écris bonjour, je passe demain.",
                         ("ecrire", "bonjour, je passe demain"))]:
    @essai(f"comprendre « {phrase} »")
    def _(phrase=phrase, attendu=attendu):
        t = parler(phrase)
        action = cerveau.commande_directe(t, [], mac.applications())
        # La ponctuation est au choix de la reconnaissance : on compare les mots.
        assert action and action[0] == attendu[0] and (
            cerveau.mots(action[1]) == cerveau.mots(attendu[1])), f"entendu {t!r}, compris {action}"
        return t, action


for phrase, attendu in [("Oui.", True), ("Non.", False), ("Non, attends.", False)]:
    @essai(f"réponse « {phrase} »")
    def _(phrase=phrase, attendu=attendu):
        t = parler(phrase, None)
        assert cerveau.est_oui(t) is attendu, f"entendu : {t!r}"
        return t


@essai("lecture de la touche Option")
def _():
    assert voix.touche_enfoncee() is False
    return "relâchée"


@essai("l'IA choisit d'ouvrir Safari")
def _():
    a = cerveau.demander("Ouvre Safari", "Finder", [], [])
    assert a[0] == "ouvrir_app" and "safari" in a[1].lower(), a
    return a


@essai("demande à deux étapes")
def _():
    fait = cerveau.executer_demande("Ouvre Notes et ensuite ouvre TextEdit", mac,
                                    print, lambda q: False)
    assert fait == ["ouvert Notes", "ouvert TextEdit"], fait
    return fait


@essai("demande libre avec l'IA")
def _():
    dit = []
    fait = cerveau.executer_demande("J'aimerais que tu ouvres la Calculatrice", mac,
                                    dit.append, lambda q: False)
    assert len(fait) == 1 and fait[0].startswith("ouvert Cal"), (fait, dit)
    return fait, dit


def roles(limite=400):
    """Pour comprendre un échec : les types d'éléments dans la fenêtre."""
    f = mac._lire(mac._application(), "AXFocusedWindow")
    file, vus = [f] if f else [], []
    while file and len(vus) < limite:
        e = file.pop(0)
        vus.append(mac._lire(e, "AXRole"))
        file.extend(mac._lire(e, "AXChildren") or [])
        if vus[-1] == "AXLink":
            print("lien vu :", mac._nom(e, "AXLink"), mac._lire(e, "AXEnabled"),
                  mac._cadre(e), "fenêtre :", mac._cadre(f), flush=True)
    return {r: vus.count(r) for r in set(vus)}


# Chrome demande une permission à la main sur les Mac de GitHub : pas essayé ici.
for nav in ("Safari",):
    @essai(f"lire une page et cliquer un lien dans {nav}")
    def _(nav=nav):
        subprocess.Popen(["open", "-a", nav, "https://example.com"])
        for _ in range(15):  # les Mac de GitHub sont lents
            time.sleep(4)
            debut = time.time()
            app, elements = mac.regarder()
            duree = time.time() - debut
            liens = [e for e in elements if e["role"] == "lien"]
            if liens:
                break
            if "Example Domain" in str(mac._lire(mac._lire(
                    mac._application(), "AXFocusedWindow"), "AXTitle")):
                cerveau.executer_demande("Descends", mac, print, lambda q: False)
        assert liens, (app, [e["nom"] for e in elements], roles())
        mac.agir("cliquer", str(liens[0]["id"]), liens[0])
        time.sleep(6)
        titre = mac._lire(mac._lire(mac._application(), "AXFocusedWindow"), "AXTitle")
        assert "Example Domain" not in (titre or ""), f"page pas changée : {titre}"
        return app, liens[0]["nom"], titre, f"lu en {duree:.1f} s"


@essai("écrire dans TextEdit et relire l'écran")
def _():
    mac.agir("ouvrir_app", "TextEdit")
    time.sleep(2)
    mac.agir("touche", "cmd+n")
    time.sleep(2)
    app, elements = mac.regarder()
    assert app == "TextEdit", f"à l'écran : {app}"
    champ = next(e for e in elements if e["champ"])
    cerveau.executer_demande("Écris Bonjour Réal, ça marche", mac, print, lambda q: False)
    lu = mac._lire(champ["ref"], "AXValue")
    assert "Bonjour Réal, ça marche" in (lu or ""), f"lu : {lu!r}"
    return lu


@essai("cliquer sur une case de TextEdit")
def _():
    _, elements = mac.regarder()
    gras = next(e for e in elements if e["role"] == "case")
    avant = mac._lire(gras["ref"], "AXValue")
    mac.agir("cliquer", str(gras["id"]), gras)
    apres = mac._lire(gras["ref"], "AXValue")
    assert avant != apres, (gras["nom"], avant, apres)
    return gras["nom"], avant, apres


print(f"{sum(resultats)} essais réussis sur {len(resultats)}")
sys.exit(not all(resultats))
