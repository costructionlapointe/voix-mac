"""L'oreille et la bouche : micro, reconnaissance vocale locale, voix du Mac."""
import os
import subprocess
import time

import numpy as np
import Quartz
import sounddevice as sd

FREQUENCE = 16000
OPTION_DROITE = 61  # code de la touche Option de droite
DUREE_MAX = 60  # secondes
# Aide la reconnaissance avec les mots courants. Jamais utilisé pour écouter un
# oui ou un non : il ne faut pas influencer cette réponse.
INDICE = ("Ouvre Safari. Clique sur Nouveau message. Écris salut, à demain. "
          "Descends. Monte. Ouvre Mail, Chrome, Notes.")
_modele = None


def touche_enfoncee():
    return bool(Quartz.CGEventSourceKeyState(
        Quartz.kCGEventSourceStateHIDSystemState, OPTION_DROITE))


def charger():
    """Charge la reconnaissance vocale (téléchargée une seule fois)."""
    global _modele
    if _modele is None:
        from faster_whisper import WhisperModel
        _modele = WhisperModel(os.environ.get("VOIXMAC_WHISPER", "small"),
                               device="cpu", compute_type="int8")


def transcrire(son, indice=None):
    if son.size < FREQUENCE * 0.3 or float(np.abs(son).max()) < 0.005:
        return ""
    segments, _ = _modele.transcribe(son, language="fr", vad_filter=True,
                                     initial_prompt=indice)
    return " ".join(s.text.strip() for s in segments).strip()


def ecouter_touche():
    """Enregistre tant que la touche est tenue, puis retourne le texte."""
    morceaux = []
    with sd.InputStream(samplerate=FREQUENCE, channels=1, dtype="float32",
                        callback=lambda d, *_: morceaux.append(d.copy())):
        fin = time.monotonic() + DUREE_MAX
        while touche_enfoncee() and time.monotonic() < fin:
            time.sleep(0.02)
        time.sleep(0.15)
    if not morceaux:
        return ""
    return transcrire(np.concatenate(morceaux).flatten(), INDICE)


def ecouter_secondes(duree):
    son = sd.rec(int(duree * FREQUENCE), samplerate=FREQUENCE, channels=1,
                 dtype="float32")
    sd.wait()
    return transcrire(son.flatten())


def dire(texte):
    print(f"  → {texte}")
    voix = os.environ.get("VOIXMAC_VOIX", "Amélie")
    # Le texte passe par l'entrée : il ne peut pas être pris pour une option.
    r = subprocess.run(["say", "-v", voix], input=texte, text=True,
                       capture_output=True)
    if r.returncode:  # voix pas installée : on prend celle du Mac
        subprocess.run(["say"], input=texte, text=True)


def bip():
    subprocess.run(["afplay", "/System/Library/Sounds/Tink.aiff"])
