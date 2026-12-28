# CapsTalk

**[English version](README.md)**

Des sous-titres traduits en direct pour tout ce que vous entendez sur votre PC, affichés par-dessus
votre jeu. CapsTalk écoute Discord par défaut, mais peut aussi écouter n'importe quel autre
programme (un jeu, un navigateur, un lecteur vidéo) ou tout le son du PC.

Quelqu'un parle anglais, mandarin, espagnol, japonais… et vous lisez ce qu'il dit en français un
instant plus tard. Tout se passe sur votre PC : pas de compte, pas d'abonnement, et rien de ce qui
est dit n'est envoyé à un serveur.

> **Version de test préliminaire.** CapsTalk est un projet personnel fait sur le temps libre. Il
> est gratuit, fourni sans garantie et sans promesse d'assistance, et il y aura des défauts. Si
> quelque chose ne va pas, le bouton **Signaler un problème…** de l'application est le meilleur
> moyen de le dire.

CapsTalk est un projet indépendant, sans lien avec Discord.

## Ce qu'il vous faut

- **Windows 10 (version 2004 ou plus récente) ou Windows 11**, 64 bits.
- **Une connexion Internet au premier lancement**, pour télécharger une seule fois les modèles vocaux.
- **De l'espace disque :** environ 2,5 Go pour les modes sur le processeur, jusqu'à 6 Go pour un
  mode sur la carte graphique. À partir de la 0.4.0 bêta 5, l'installateur demande où tout
  mettre : tout peut donc aller sur un autre disque que celui de Windows (qui n'a alors besoin
  que d'environ 0,3 Go libres pendant l'installation ou une mise à jour). Les modèles
  téléchargés, presque toute la place, peuvent aussi être déplacés plus tard : **Paramètres
  avancés… → À propos → Fichiers téléchargés**.
- **Carte graphique :**
  - **NVIDIA :** les modes rapides et les plus précis.
  - **Carte AMD ou Intel avec 4 Go ou plus :** l'application démarre sur le processeur et propose
    un mode de plus, **Carte AMD / Intel (expérimental)**, qui fait tourner la partie lourde du
    grand modèle vocal sur la carte. Il est plus précis que les modes sur le processeur, mais ne
    soulage pas le processeur. Essayé sur une seule carte AMD pour l'instant (une Radeon
    RX 6700 XT) et sur aucune carte Intel. Si les sous-titres arrivent en retard ou si le jeu
    saccade, revenez au mode **Léger**.
  - **Puce graphique intégrée, ou aucune carte :** l'application fonctionne sur le processeur. Le
    mode **Processeur** est à peu près aussi précis que le mode NVIDIA intermédiaire, avec des
    sous-titres quelques secondes après chaque phrase ; le mode **Léger** sollicite moins le
    processeur et est moins précis.

  Au premier lancement, l'application regarde votre carte graphique et propose un mode. Vous
  pouvez le changer ensuite.

## Installation (environ 5 minutes, surtout du téléchargement)

1. Ouvrez la page **[Releases](../../releases)** et téléchargez **`CapsTalkSetup.exe`**.
2. Lancez-le. Windows affiche un cadre bleu **« Windows a protégé votre ordinateur »**, parce
   qu'un projet amateur comme celui-ci n'est pas signé avec un certificat payant. Cliquez sur
   **Informations complémentaires**, puis sur **Exécuter quand même**.
3. L'installateur indique où CapsTalk sera installé et la place libre sur ce disque. Cliquez
   sur **Installer**, ou d'abord sur **Modifier…** pour mettre le programme et ses modèles sur
   un autre disque. Cela prend quelques secondes, ne demande aucun droit d'administrateur, et
   ajoute CapsTalk au menu Démarrer et sur le bureau. (Jusqu'à la 0.4.0 bêta 4, il n'y a qu'un
   bouton **OK** et tout va sur le disque de Windows.)
4. Répondez aux questions : **votre langue**, les **langues que vous allez entendre**, et un
   **mode de performance** (l'application en recommande un pour votre PC). Cliquez sur **Démarrer**.
5. Attendez la fin des téléchargements, affichés avec une barre de progression : le modèle vocal
   (1 à 3 Go) et, avec une carte NVIDIA, les fichiers pour la carte graphique (environ 1,2 Go).
   Si la connexion se coupe, le téléchargement reprend tout seul quand elle revient.
6. Un cadre en pointillés apparaît : c'est là que s'afficheront les sous-titres. Faites-le glisser
   où vous voulez, puis cliquez sur **Verrouiller les sous-titres**.
7. Rejoignez un salon vocal et laissez quelqu'un parler. Le voyant de la fenêtre principale est
   vert quand l'application écoute, et la liste **Premiers pas** se coche toute seule à mesure
   que chaque étape fonctionne.

**Dans votre jeu, choisissez le mode d'affichage Sans bordure ou Fenêtré.** En plein écran
exclusif, Windows ne peut rien afficher par-dessus le jeu, sous-titres compris ; l'application
vous prévient si elle le remarque.

Vous n'utilisez pas Discord ? Choisissez un autre programme, ou **Tout le son de ce PC**, dans la
liste **Écouter**.

### Mettre à jour, désinstaller

- **Mise à jour :** l'application vous prévient quand une nouvelle version est sortie. Cliquez sur
  **Mettre à jour** dans cet avis : l'application télécharge le nouvel installateur depuis les
  versions publiées de ce projet, vérifie que c'est exactement le fichier indiqué par GitHub
  (taille et SHA-256), puis l'installe. Vos réglages et les modèles déjà téléchargés sont
  conservés, et un programme installé sur un autre disque est mis à jour là où il se trouve.
  Elle ne se met jamais à jour toute seule. Jusqu'à la 0.4.0 bêta 4, l'avis ouvre
  seulement la page de téléchargement : téléchargez-y le nouveau `CapsTalkSetup.exe` et lancez-le
  par-dessus l'ancien.
- **Déplacer sur un autre disque :** relancez l'installateur et choisissez le nouvel emplacement
  avec **Modifier…**. Le programme est déplacé, et les modèles suivent au démarrage suivant
  (sauf si vous leur avez choisi vous-même un emplacement dans l'application).
- **Désinstaller :** Paramètres Windows → Applications → Applications installées → CapsTalk →
  Désinstaller. Le programme et les modèles téléchargés sont supprimés, où qu'ils soient ; sur
  un autre disque, seul le dossier `CapsTalk` de l'application est touché.

### En cas de problème

| Ce que vous voyez | Que faire |
|---|---|
| Pas de sous-titres par-dessus le jeu | Mettez le jeu en mode Sans bordure ou Fenêtré. |
| « En attente du démarrage de Discord… » | Lancez Discord, ou choisissez un autre programme dans **Écouter**. |
| « Pas de connexion Internet… » au premier lancement | Vérifiez la connexion. L'application réessaie toute seule ; **Réessayer** relance tout de suite. |
| « Espace disque insuffisant… » | Libérez la quantité indiquée, ou cliquez sur **Utiliser un autre disque…** sous le message et choisissez un disque qui a de la place : les modèles y sont conservés, et ce qui est déjà téléchargé y est déplacé. L'application continue toute seule. (Jusqu'à la 0.4.0 bêta 4, ce bouton n'existe pas : installez la dernière version par-dessus.) |
| L'application annonce « pas de connexion Internet » alors qu'Internet fonctionne (l'avis de mise à jour n'arrive jamais, un signalement ne part pas ; jusqu'à la 0.4.0 bêta 4) | Téléchargez le dernier `CapsTalkSetup.exe` sur la [page des versions](https://github.com/Tedsticle/capstalk/releases) et lancez-le par-dessus l'ancien. À partir de la 0.4.0 bêta 5, l'application ne dépend plus des certificats de sécurité que Windows a déjà récupérés ou non. |
| Les sous-titres ont du retard ou le jeu saccade | Choisissez un mode plus léger dans **Performances**. |
| Les mots de votre jeu sont mal écrits | Choisissez le jeu dans **Vocabulaire de jeu** (Hunt: Showdown est inclus). |
| Autre chose | Cliquez sur **Signaler un problème…**. La fenêtre montre exactement ce qui sera envoyé, et jamais ce que quelqu'un a dit. |
| Vous avez quelque chose à dire : un souhait, une idée, une traduction médiocre | Cliquez sur **Donner votre avis…** (**Proposer une idée…** jusqu'à la bêta 2). Seuls votre texte, la version de l'application, vos langues et votre mode de performance sont envoyés. |
| La fenêtre est trop claire | Cliquez sur la petite lune en haut à droite de la fenêtre principale (jusqu'à la bêta 2 : **Paramètres avancés… → À propos → Apparence**, choisissez **Mode sombre**). |

## Raccourcis clavier

| Raccourci | Action |
|---|---|
| Ctrl+Alt+E | Déplacer / redimensionner les sous-titres (appuyez de nouveau pour verrouiller) |
| Ctrl+Alt+T | Afficher / masquer les sous-titres |
| Ctrl+Alt+C | Effacer les sous-titres |
| Ctrl+Alt+P | Mettre l'écoute en pause / la reprendre |

Fermer la fenêtre ne quitte pas l'application : elle reste à côté de l'horloge.

## Vie privée

- Le son est traité en mémoire sur votre PC et n'en sort jamais.
- L'application n'utilise Internet que pour trois choses : le téléchargement des modèles (une
  seule fois), la recherche d'une nouvelle version au démarrage (désactivable dans Paramètres
  avancés → À propos) et son téléchargement quand vous cliquez sur **Mettre à jour**, et l'envoi
  d'un rapport, uniquement quand vous cliquez sur **Envoyer le rapport**.
- L'enregistrement des conversations dans un fichier est **désactivé** par défaut.

## Précision

La traduction est automatique : elle donne le sens, mais des détails peuvent être faux. De
l'anglais vers le français, c'est la combinaison la plus fiable mesurée jusqu'ici ; le chinois, le
coréen et l'hindi vers le français sont nettement moins bons. Dans une vraie conversation vocale
(son compressé, plusieurs personnes qui parlent en même temps, argot de jeu), attendez-vous à
moins bien que sur des enregistrements propres. Prenez les sous-titres comme une aide, pas comme
une traduction certifiée.

Le reste de la documentation (mesures détaillées, anti-triche, code source, licence GPL-3.0) est
en anglais dans le [README principal](README.md).
