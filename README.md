# ef-bot : exercices automatiques sur Espagnol Facile

Un assistant en ligne de commande qui enchaîne des exercices variés sur
[espagnolfacile.com](https://www.espagnolfacile.com) : il pose les questions utiles
(compte, connexion, nombre d'exercices, niveaux…), choisit les exercices, les remplit
et les envoie, puis fait un compte rendu.

Projet de loisir, pour le plaisir de faire un programme qui marche.

> ⚠️ Les conditions d'utilisation du site (article 15) demandent de n'y accéder que par
> son interface. Ce programme passe par un vrai navigateur et fait des pauses entre les
> exercices, mais reste un robot : utilise-le avec modération, ton compte pourrait être bloqué.

## Démarrage rapide

Il faut Python 3.10 ou plus récent et git. Ensuite :

```bash
git clone https://github.com/UlyssouLV/espagnol-facile-bot.git
cd espagnol-facile-bot
```

| | Mac / Linux | Windows |
|---|---|---|
| **Installer** (une seule fois) | `./installer.sh` | double-clic sur `installer.bat` |
| **Lancer** | `./lancer.sh` | double-clic sur `lancer.bat` |
| **Juste voir la liste prévue** | `./lancer.sh --dry-run` | `lancer.bat --dry-run` dans un terminal |

`installer` vérifie la version de Python, crée l'environnement `.venv`, installe les
bibliothèques et le navigateur Chromium, puis lance les tests. `lancer` fait l'installation
tout seul si elle n'a pas encore été faite.

## Installation à la main (si les scripts ne marchent pas)

**Mac / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
playwright install chromium    # Linux : playwright install --with-deps chromium
pytest                         # doit afficher « 6 passed »
```

**Windows (PowerShell)**

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1     # si refusé : Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
pip install -e ".[dev]"
playwright install chromium
pytest
```

## Lancement sans les scripts

À chaque nouvelle session de terminal, active d'abord l'environnement depuis le dossier du projet :

```bash
source .venv/bin/activate      # Windows : .venv\Scripts\Activate.ps1
```

Puis :

```bash
ef-bot             # l'assistant pose ses questions, montre la liste prévue, puis lance
ef-bot --dry-run   # montre seulement les exercices qui seraient choisis, sans rien envoyer
```

Sans activer l'environnement, ça marche aussi : `.venv/bin/ef-bot` (Windows : `.venv\Scripts\ef-bot`).
Pour un premier essai, demande 5 exercices et connecte-toi à la main dans la fenêtre du navigateur.

L'assistant demande :

1. si tu as un compte (il peut ouvrir la page d'inscription, ou continuer sans compte,
   mais alors les notes ne sont pas enregistrées) ;
2. comment te connecter : session enregistrée la dernière fois, identifiants tapés dans
   le terminal, ou connexion à la main dans la fenêtre du navigateur ;
3. le nombre d'exercices (50 par défaut) ;
4. les niveaux de difficulté (★ à ★★★, tous par défaut) ;
5. les mots à exclure des titres (`couleur` par défaut) ;
6. le pourcentage de bonnes réponses visé (100 par défaut) ;
7. s'il faut afficher le navigateur, et la pause entre deux exercices (4 à 9 s).

Pour ne pas retaper tes identifiants, copie `.env.example` en `.env` et remplis-le.
Le mot de passe n'est jamais enregistré ailleurs ; après une connexion réussie, seuls les
cookies de session sont gardés dans `.session/state.json` (ignoré par git).

## Comment ça marche

- **Catalogue** : la liste « top » du site (`liaison.php?liaison=_top_`, environ
  1 000 exercices) donne pour chaque exercice son titre, ses étoiles et, une fois
  connecté, ta note s'il est déjà fait.
- **Choix** (`ef_bot/catalog.py`) : chaque exercice est rangé dans une catégorie d'après son
  titre (Conjugaison, Grammaire, Compréhension, Dictée, Vocabulaire, Divers). Les niveaux
  demandés sont répartis à parts égales et les catégories tournent, pour éviter
  d'enchaîner des exercices de même type. Les exercices déjà faits (notés sur le site ou
  listés dans `runs/history.json`) sont écartés.
- **Réponses** (`ef_bot/answers.py`) : la page de chaque exercice contient la correction
  dans des champs cachés `r1`, `r2`… qui correspondent aux champs de réponse `p1`, `p2`…
  Quand plusieurs réponses sont acceptées, elles sont séparées par `§`. Si le taux visé est
  inférieur à 100 %, certaines réponses sont volontairement fausses (une autre option, ou
  un champ vide).
- **Navigateur** (`ef_bot/browser.py`) : Playwright ouvre Chromium, ferme la bannière
  cookies en refusant, remplit le formulaire `form2`, clique sur « CORRECTION » et lit la
  note (« Votre note : 95% (19/20) »).
- **Compte rendu** : un CSV par exécution dans `runs/`.

Types d'exercices pris en charge : listes déroulantes, champs à remplir, phrases à
reconstituer. Ceux qui demandent de remettre des lignes dans l'ordre sont ignorés, et le
programme passe au suivant.

## Tests

```bash
pip install -e ".[dev]"
pytest
```

## Limites connues

- La connexion par identifiants n'a pas pu être testée sans compte ; si elle échoue,
  choisis « Me connecter moi-même dans la fenêtre du navigateur ».
- Le classement par catégorie se fait sur les mots du titre, c'est approximatif.
- Si le site change sa structure, le programme s'arrête après 5 erreurs d'affilée.
