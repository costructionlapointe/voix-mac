import unittest

from voixmac import cerveau as c

ECRAN = [
    {"id": 1, "role": "bouton", "nom": "Nouveau message"},
    {"id": 2, "role": "bouton", "nom": "Envoyer"},
    {"id": 3, "role": "bouton", "nom": ""},
    {"id": 4, "role": "bouton", "nom": "Répondre à tous"},
]


class FauxMac:
    def __init__(self, brise=False):
        self.fait, self.brise = [], brise

    def regarder(self):
        return "Mail", ECRAN

    def applications(self):
        return ["Safari", "Mail", "TextEdit", "Notes"]

    def agir(self, action, valeur, el=None):
        if self.brise:
            raise RuntimeError("bloqué")
        self.fait.append((action, valeur))
        return f"{action} {valeur}"


def lancer(phrase, reponses=(), ok=False, arret=lambda: False, mac=None):
    mac, dit, questions = mac or FauxMac(), [], []
    suite = iter(reponses)

    def confirmer(q):
        questions.append(q)
        return ok
    c.executer_demande(phrase, mac, dit.append, confirmer,
                       demander=lambda *a: next(suite), arret=arret)
    return mac.fait, dit, questions


class Confirmations(unittest.TestCase):
    def test_actions_delicates(self):
        for action, valeur in [("cliquer", "2"), ("cliquer", "3"), ("cliquer", "4"),
                               ("touche", "entree"), ("touche", "Entrée"),
                               ("touche", "cmd+q"), ("touche", "cmd+v"),
                               ("ouvrir_site", "https://x.com/?q=secret")]:
            self.assertTrue(c.raison_confirmation(action, valeur, ECRAN), (action, valeur))

    def test_actions_sures(self):
        for action, valeur in [("cliquer", "1"), ("touche", "tab"),
                               ("ecrire", "envoyer"), ("ouvrir_app", "Mail"),
                               ("ouvrir_site", "https://google.ca")]:
            self.assertIsNone(c.raison_confirmation(action, valeur, ECRAN))

    def test_oui_clair_seulement(self):
        for r in ["Oui.", "ouais", "OK vas-y", "correct"]:
            self.assertTrue(c.est_oui(r), r)
        for r in ["", "non", "oui non attends", "pas ok", "euh", "Sous-titrage"]:
            self.assertFalse(c.est_oui(r), r)


class Deroulement(unittest.TestCase):
    def test_refus_ne_fait_rien(self):
        fait, dit, questions = lancer("clique sur envoyer")
        self.assertEqual(fait, [])
        self.assertEqual(len(questions), 1)

    def test_oui_execute(self):
        self.assertEqual(lancer("clique sur envoyer", ok=True)[0], [("cliquer", "2")])

    def test_ecrire_direct(self):
        self.assertEqual(lancer("Écris bonjour et merci.")[0], [("ecrire", "bonjour et merci")])

    def test_ouvrir_direct_meme_mal_entendu(self):
        for p in ["Ouvre Safari.", "Ouvre sa farie.", "ouvre l'application safari",
                  "Va dans Safari"]:
            self.assertEqual(lancer(p)[0], [("ouvrir_app", "Safari")], p)

    def test_noms_francais(self):
        apps = ["Calculator", "System Settings", "Google Chrome", "Notes"]
        for dit, vrai in [("la Calculatrice", "Calculator"), ("Réglages", "System Settings"),
                          ("Chrome", "Google Chrome"), ("mes notes", "Notes"),
                          ("mon CRM", None)]:
            self.assertEqual(c.trouver_app(dit, apps), vrai, dit)

    def test_app_inconnue_va_a_ia(self):
        self.assertEqual(lancer("Ouvre mon CRM", [("dire", "Quelle adresse ?")])[0], [])

    def test_plusieurs_etapes(self):
        fait, dit, _ = lancer("commence un message dans Mail", [
            ("ouvrir_app", "Mail"), ("cliquer", "1"), ("fini", "C'est prêt.")])
        self.assertEqual(fait, [("ouvrir_app", "Mail"), ("cliquer", "1")])
        self.assertEqual(dit, ["C'est prêt."])

    def test_numero_inexistant(self):
        fait, _, _ = lancer("fais ça", [("cliquer", "99"), ("dire", "Introuvable")])
        self.assertEqual(fait, [])

    def test_arret_pendant_reflexion(self):
        etats = iter([False, True])
        fait, dit, _ = lancer("fais ça", [("ouvrir_app", "Mail")], arret=lambda: next(etats))
        self.assertEqual((fait, dit), ([], ["J'arrête."]))

    def test_ia_qui_se_repete(self):
        a, b = ("ouvrir_app", "Notes"), ("ouvrir_app", "TextEdit")
        fait, dit, _ = lancer("prépare Notes avec TextEdit", [a, b, a, b])
        self.assertEqual(fait, [a, b])
        self.assertEqual(len(dit), 1)

    def test_meme_app_deux_noms(self):
        fait, _, _ = lancer("je veux compter", [("ouvrir_app", "TextEdit"),
                                                ("ouvrir_app", "text edit")])
        self.assertEqual(fait, [("ouvrir_app", "TextEdit")])

    def test_deux_etapes_sans_ia(self):
        self.assertEqual(lancer("Ouvre Notes et ensuite écris bonjour et merci.")[0],
                         [("ouvrir_app", "Notes"), ("ecrire", "bonjour et merci")])

    def test_texte_invente_demande_ok(self):
        fait, _, questions = lancer("prépare une note", [("ecrire", "Bonjour")])
        self.assertEqual((fait, len(questions)), ([], 1))

    def test_ia_ne_reecrit_pas(self):
        fait, _, _ = lancer("mets bonjour dans la note", [("ecrire", "bonjour")] * 9)
        self.assertEqual(fait, [("ecrire", "bonjour")])

    def test_limite_etapes(self):
        fait, dit, _ = lancer("tourne en rond", [("defiler", "bas")] * 20)
        self.assertEqual(len(fait), 8)
        self.assertIn("pas fini", dit[-1])

    def test_echec_direct_est_dit(self):
        _, dit, _ = lancer("descends", mac=FauxMac(brise=True))
        self.assertIn("pas marché", dit[0])


class Reponses(unittest.TestCase):
    def test_action_inconnue(self):
        with self.assertRaises(ValueError):
            c.lire_reponse('{"action": "formater", "valeur": ""}')


if __name__ == "__main__":
    unittest.main()
