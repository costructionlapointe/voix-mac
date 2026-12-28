"""Essai sur un vrai Mac : voix, IA, lecture de l'écran, clavier et clics.

    .venv/bin/python -m tests.essai_mac
"""
import subprocess
import sys
import tempfile
import time
import traceback
import wave

import numpy as np

from voixmac import cerveau, mac, voix

resultats = []


def essai(nom):
    def deco(f):
        debut = time.time()
        try:
            detail, ok = f(), True
        except Exception as e:
            traceback.print_exc()
            detail, ok = repr(e), False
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


@essai("demande à deux étapes avec l'IA")
def _():
    dit = []
    fait = cerveau.executer_demande("Ouvre Notes et ensuite ouvre TextEdit", mac,
                                    dit.append, lambda q: False)
    assert "ouvert Notes" in fait and "ouvert TextEdit" in fait, (fait, dit)
    return fait, dit


@essai("ouvrir Safari et lire la page")
def _():
    cerveau.executer_demande("Ouvre Safari", mac, print, lambda q: False)
    mac.agir("ouvrir_site", "https://example.com")
    time.sleep(5)
    app, elements = mac.regarder()
    liens = [e["nom"] for e in elements if e["role"] == "lien"]
    assert app == "Safari" and liens, (app, [e["nom"] for e in elements])
    return liens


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
