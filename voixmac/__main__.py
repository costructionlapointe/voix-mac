"""Point de départ : tiens Option droite, parle, lâche."""
import sys
import time
import urllib.error

from . import cerveau, mac, voix


def confirmer(question):
    """Pose la question à voix haute. Sans un oui clair, c'est non."""
    voix.dire(question + " Dis oui ou non après le bip.")
    voix.bip()
    reponse = voix.ecouter_secondes(4)
    print(f"  Réponse entendue : {reponse or '(rien)'}")
    return cerveau.est_oui(reponse)


def main():
    if not mac.permission_ok():
        sys.exit("Donne l'accès à Terminal dans Réglages Système > "
                 "Confidentialité et sécurité > Accessibilité, puis relance.")
    print("Je charge la reconnaissance vocale (plus long la première fois)…")
    voix.charger()
    print("\nPrêt. Tiens la touche Option de DROITE, parle, puis lâche.")
    print("Pèse dessus pendant que ça travaille pour arrêter. Ctrl+C pour quitter.\n")
    while True:
        if not voix.touche_enfoncee():
            time.sleep(0.03)
            continue
        try:
            phrase = voix.ecouter_touche()
            if not phrase:
                print("  (rien entendu)")
                continue
            print(f"Toi : {phrase}")
            cerveau.executer_demande(phrase, mac, voix.dire, confirmer,
                                     arret=voix.touche_enfoncee)
        except urllib.error.URLError as e:
            print(f"  Erreur : {e}")
            voix.dire("Je ne rejoins pas l'IA. Vérifie qu'Ollama est ouvert.")
        except Exception as e:
            print(f"  Erreur : {e}")
            voix.dire("Il y a eu une erreur. Elle est écrite dans la fenêtre.")
        while voix.touche_enfoncee():  # ne pas repartir sur la touche d'arrêt
            time.sleep(0.03)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nBye.")
