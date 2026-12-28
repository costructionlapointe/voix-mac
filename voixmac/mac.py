"""Les yeux et les mains : lit l'écran et agit, par l'accessibilité de macOS."""
import subprocess
import time
from collections import deque
from pathlib import Path

import ApplicationServices as AS
import Quartz

from .cerveau import simplifier, trouver_app

ROLES = {
    "AXButton": "bouton", "AXLink": "lien", "AXTextField": "champ",
    "AXTextArea": "zone de texte", "AXCheckBox": "case",
    "AXRadioButton": "choix", "AXPopUpButton": "menu déroulant",
    "AXMenuButton": "menu", "AXComboBox": "liste", "AXMenuItem": "menu",
    "AXMenuBarItem": "menu", "AXSearchField": "recherche",
}
CHAMPS = {"AXTextField", "AXTextArea", "AXComboBox", "AXSearchField"}
MAX_ELEMENTS = 120
TEMPS_MAX = 8.0  # secondes pour lire l'écran

TOUCHES = {
    "entree": 36, "tab": 48, "espace": 49, "retour": 51, "echap": 53,
    "gauche": 123, "droite": 124, "bas": 125, "haut": 126,
}
# Position des lettres sur le clavier (identique en anglais et canadien-français).
LETTRES = {
    "a": 0, "s": 1, "d": 2, "f": 3, "h": 4, "g": 5, "z": 6, "x": 7, "c": 8,
    "v": 9, "b": 11, "q": 12, "w": 13, "e": 14, "r": 15, "y": 16, "t": 17,
    "o": 31, "u": 32, "i": 34, "p": 35, "l": 37, "j": 38, "k": 40, "n": 45,
    "m": 46,
}
MODIFS = {
    "cmd": Quartz.kCGEventFlagMaskCommand, "maj": Quartz.kCGEventFlagMaskShift,
    "option": Quartz.kCGEventFlagMaskAlternate,
    "ctrl": Quartz.kCGEventFlagMaskControl,
}


def permission_ok():
    """Vérifie l'accès Accessibilité ; macOS affiche la demande au besoin."""
    return bool(AS.AXIsProcessTrustedWithOptions(
        {AS.kAXTrustedCheckOptionPrompt: True}))


def applications():
    """Noms des applications installées."""
    dossiers = ["/Applications", "/Applications/Utilities", "/System/Applications",
                "/System/Applications/Utilities", Path.home() / "Applications",
                "/System/Volumes/Preboot/Cryptexes/App/System/Applications"]
    return sorted({a.stem for d in dossiers for a in Path(d).glob("*.app")})


def _lire(element, attribut):
    erreur, valeur = AS.AXUIElementCopyAttributeValue(element, attribut, None)
    return valeur if erreur == 0 else None


def _cadre(element):
    if element is None:
        return None
    pos, taille = _lire(element, "AXPosition"), _lire(element, "AXSize")
    if pos is None or taille is None:
        cadre = _lire(element, "AXFrame")
        ok, r = AS.AXValueGetValue(cadre, AS.kAXValueCGRectType, None) if cadre else (0, 0)
        return (r.origin.x, r.origin.y, r.size.width, r.size.height) if ok else None
    ok1, p = AS.AXValueGetValue(pos, AS.kAXValueCGPointType, None)
    ok2, t = AS.AXValueGetValue(taille, AS.kAXValueCGSizeType, None)
    return (p.x, p.y, t.width, t.height) if ok1 and ok2 else None


def _nom(element, role):
    for attribut in ("AXTitle", "AXDescription", "AXPlaceholderValue", "AXHelp"):
        v = _lire(element, attribut)
        if isinstance(v, str) and v.strip():
            return " ".join(v.split())[:100]
    # Liens et boutons du Web : le nom est souvent dans un texte à l'intérieur.
    if role not in CHAMPS:
        for enfant in list(_lire(element, "AXChildren") or [])[:4]:
            for attribut in ("AXValue", "AXTitle", "AXDescription"):
                v = _lire(enfant, attribut)
                if isinstance(v, str) and v.strip():
                    return " ".join(v.split())[:100]
    return ""


def _application():
    app = _lire(AS.AXUIElementCreateSystemWide(), "AXFocusedApplication")
    if app is None:
        # Certaines applis (Safari) ne répondent pas ici : on prend celle de la
        # fenêtre du dessus.
        fenetres = Quartz.CGWindowListCopyWindowInfo(
            Quartz.kCGWindowListOptionOnScreenOnly
            | Quartz.kCGWindowListExcludeDesktopElements, Quartz.kCGNullWindowID)
        pid = next((f["kCGWindowOwnerPID"] for f in fenetres or []
                    if f.get("kCGWindowLayer") == 0), None)
        app = AS.AXUIElementCreateApplication(pid) if pid else None
    if app is not None:
        # Chrome et les applis semblables cachent leur contenu sans ceci.
        AS.AXUIElementSetAttributeValue(app, "AXManualAccessibility", True)
        AS.AXUIElementSetAttributeValue(app, "AXEnhancedUserInterface", True)
        AS.AXUIElementSetMessagingTimeout(app, 1.0)
    return app


def regarder(essais=4):
    """Retourne (nom de l'application, éléments visibles sur lesquels agir)."""
    for i in range(essais):
        nom, elements = _regarder()
        if elements:
            break
        if i < essais - 1:
            time.sleep(1)  # l'application est peut-être en train d'ouvrir
    return nom, elements


def _regarder():
    app = _application()
    if app is None:
        return "inconnue", []
    nom_app = _lire(app, "AXTitle") or "inconnue"
    fenetre = _lire(app, "AXFocusedWindow") or _lire(app, "AXMainWindow")
    if fenetre is None:
        return nom_app, []
    limites = _cadre(fenetre)
    # La page Web passe avant les barres d'outils : c'est elle qui compte le plus.
    page, reste = deque(), deque([fenetre])
    elements, fin = [], time.monotonic() + TEMPS_MAX
    while (page or reste) and len(elements) < MAX_ELEMENTS and time.monotonic() < fin:
        dans_page = bool(page)
        courant = page.popleft() if page else reste.popleft()
        role = _lire(courant, "AXRole")
        if role in ROLES and (role == "AXLink"
                              or _lire(courant, "AXEnabled") is not False):
            cadre = _cadre(courant)
            if cadre and _visible(cadre, limites):
                elements.append({"id": len(elements) + 1, "role": ROLES[role],
                                 "nom": _nom(courant, role), "ref": courant,
                                 "champ": role in CHAMPS})
        (page if dans_page or role == "AXWebArea" else reste).extend(
            _lire(courant, "AXChildren") or [])
    return nom_app, elements


def _visible(cadre, limites):
    x, y, l, h = cadre
    if l < 2 or h < 2:
        return False
    if not limites:
        return True
    cx, cy = x + l / 2, y + h / 2
    fx, fy, fl, fh = limites
    return fx <= cx <= fx + fl and fy <= cy <= fy + fh


def _poster(evenement):
    Quartz.CGEventPost(Quartz.kCGHIDEventTap, evenement)


def _cliquer(el):
    ref = el["ref"]
    if not el["champ"] and AS.AXUIElementPerformAction(ref, "AXPress") == 0:
        return
    cadre = _cadre(ref)  # relu maintenant, au cas où l'écran a bougé
    if not cadre:
        raise RuntimeError("l'élément n'est plus à l'écran")
    centre = (cadre[0] + cadre[2] / 2, cadre[1] + cadre[3] / 2)
    for type_ in (Quartz.kCGEventMouseMoved, Quartz.kCGEventLeftMouseDown,
                  Quartz.kCGEventLeftMouseUp):
        _poster(Quartz.CGEventCreateMouseEvent(
            None, type_, centre, Quartz.kCGMouseButtonLeft))
        time.sleep(0.05)


def _ecrire(texte):
    # Pas de retour de ligne : dans un clavardage, il enverrait le message.
    texte = " ".join(texte.split())
    for caractere in texte:
        for appuye in (True, False):
            e = Quartz.CGEventCreateKeyboardEvent(None, 0, appuye)
            Quartz.CGEventSetFlags(e, 0)
            unites = len(caractere.encode("utf-16-le")) // 2
            Quartz.CGEventKeyboardSetUnicodeString(e, unites, caractere)
            _poster(e)
        time.sleep(0.008)
    return texte


def _touche(combinaison):
    *modifs, touche = [t.strip() for t in simplifier(combinaison).split("+")]
    code = TOUCHES.get(touche, LETTRES.get(touche))
    if code is None or any(m not in MODIFS for m in modifs):
        raise ValueError(f"touche inconnue : {combinaison}")
    drapeaux = 0
    for m in modifs:
        drapeaux |= MODIFS[m]
    for appuye in (True, False):
        e = Quartz.CGEventCreateKeyboardEvent(None, code, appuye)
        Quartz.CGEventSetFlags(e, drapeaux)
        _poster(e)
        time.sleep(0.03)


def agir(action, valeur, el=None):
    """Exécute une action et retourne une phrase qui dit ce qui a été fait."""
    if action == "ouvrir_app":
        valeur = trouver_app(valeur, applications()) or valeur
        r = subprocess.run(["open", "-a", valeur], capture_output=True, text=True,
                           timeout=30)
        if r.returncode:
            raise RuntimeError(f"je ne trouve pas l'application {valeur}")
        attente, fait = 1.5, f"ouvert {valeur}"
    elif action == "ouvrir_site":
        if not valeur.startswith("https://"):
            raise ValueError("l'adresse doit commencer par https://")
        subprocess.run(["open", valeur], check=True, timeout=30)
        attente, fait = 3.0, f"ouvert {valeur}"
    elif action == "cliquer":
        _cliquer(el)
        attente, fait = 1.0, f"cliqué sur {el['nom'] or 'un élément sans nom'}"
    elif action == "ecrire":
        attente, fait = 0.3, f"écrit « {_ecrire(valeur)} »"
    elif action == "touche":
        _touche(valeur)
        attente, fait = 0.8, f"pesé sur {valeur}"
    elif action == "defiler":
        sens = 8 if simplifier(valeur).strip() == "haut" else -8
        # La page qui défile est celle sous la souris : on la met dans la fenêtre.
        app = _application()
        cadre = _cadre(_lire(app, "AXFocusedWindow")) if app else None
        if cadre:
            _poster(Quartz.CGEventCreateMouseEvent(
                None, Quartz.kCGEventMouseMoved,
                (cadre[0] + cadre[2] / 2, cadre[1] + cadre[3] / 2), 0))
            time.sleep(0.1)
        _poster(Quartz.CGEventCreateScrollWheelEvent(
            None, Quartz.kCGScrollEventUnitLine, 1, sens))
        attente, fait = 0.5, f"défilé vers le {valeur}"
    else:
        raise ValueError(f"action inconnue : {action}")
    time.sleep(attente)
    return fait
