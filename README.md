# Voix-Mac

Contrôle ton Mac à la voix, en français québécois. Gratuit et à code ouvert :
la reconnaissance vocale et l'IA roulent sur ton Mac, sans abonnement.

> **Version d'essai.** Essayé sur un Mac de GitHub (macOS 15), avec une voix de
> synthèse : installation, reconnaissance vocale, ouvrir une application, écrire
> et cliquer dans TextEdit. Pas encore essayé : un vrai micro, la touche Option,
> Chrome, et cliquer un lien dans une page Web.

## Installer

1. Installe [Ollama](https://ollama.com/download) et ouvre-le une fois.
2. Dans Terminal, tape `bash `, glisse le fichier `installer.command` dans la
   fenêtre, puis pèse sur Entrée. Il faut Python 3.10 ou plus récent ;
   l'installateur ouvre la bonne page s'il manque.
3. Fais pareil avec `lancer.command`.
4. Accepte les accès **Accessibilité** et **Micro** pour Terminal, puis relance.

## Utiliser

Tiens la touche **Option de droite**, parle, puis lâche.

| Tu dis | Ça fait |
|---|---|
| « Ouvre Safari » | ouvre l'application |
| « Clique sur Nouveau message » | clique sur ce bouton |
| « Écris bonjour, je passe demain » | écrit ces mots tels quels |
| « Descends » / « Monte » | fait défiler la page |

Pour arrêter pendant que ça travaille, pèse sur Option de droite.

## Sécurité

- Avant un bouton comme Envoyer, Payer ou Supprimer, un bouton sans nom ou la
  touche Entrée, Voix-Mac demande ton OK. Sans un « oui » clair, il ne fait rien.
- Cette protection se fie au nom des boutons : elle peut en manquer un. Ne
  l'utilise pas pour la banque et reste devant l'écran.
- Internet sert à télécharger les modèles à l'installation et au premier départ.

## Réglages

Variables d'environnement : `VOIXMAC_MODELE` (IA d'Ollama), `VOIXMAC_WHISPER`
(`base`, `small`, `medium`) et `VOIXMAC_VOIX` (voix du Mac, `Amélie` par défaut).

## Tests

    python3 -m unittest discover -s tests -t .

Licence MIT. Projet indépendant.
