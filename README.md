# MotionCoach & Arcade IA

Application web interactive connectée à une webcam qui analyse le corps humain en temps réel, **sans aucun capteur physique**. Propulsée par Python et MediaPipe (Pose Landmarker), elle détecte 33 points clés anatomiques pour suivre les mouvements et mesurer les angles articulaires.

Deux expériences sur une même interface :

- **Coach IA** : comptage automatique des répétitions, analyse biomécanique et correction posturale en direct.
- **Mini-Jeu Arcade** : un jeu contrôlé uniquement par les mouvements du corps, pensé pour animer le stand des **72h de l'ESI**.

## Fonctionnalités

### Mode Coach IA
- Exercices : squats, pompes, tractions (articulations surveillées configurées automatiquement)
- Squelette superposé à la vidéo et angle clé affiché en direct
- Détection des phases : position haute, descente, point bas, remontée
- Classification des répétitions : **Parfaite**, **À corriger**, **Non complète**
- Jauge de profondeur, conseils posturaux à l'écran, synthèse vocale optionnelle

### Mode Mini-Jeu
- Parties de 40 secondes, précédées d'un compte à rebours de calibration
- Obstacles à franchir : se baisser (squat), esquiver latéralement, lever les bras
- Cibles bonus à attraper avec les poignets
- Combos et multiplicateur de score (jusqu'à x5)
- Deux modes : **Corps entier** et **Haut du corps** (pour jouer dans un espace restreint)
- Classement des meilleurs scores de la journée

## Architecture

```
Navigateur (HTML / CSS / JS)                Backend Python (FastAPI)
┌──────────────────────────┐   WebSocket   ┌──────────────────────────────┐
│ Capture webcam           │  frames JPEG  │ OpenCV + MediaPipe Pose      │
│ Affichage vidéo miroir   │ ────────────► │ Calcul des angles            │
│ Squelette, angles, jeu   │ ◄──────────── │ Machine à états (répétitions)│
│ Panneau score / coach    │  JSON (états) │ Moteur de jeu et scoring     │
└──────────────────────────┘               └──────────────────────────────┘
```

## Structure du projet

```
motioncoach/
├── main.py            # Serveur FastAPI, WebSocket, MediaPipe, classement
├── geometry.py        # Calcul d'angles et distances
├── coach.py           # Exercices, machine à états, conseils posturaux
├── game.py            # Moteur du mini-jeu et scoring
├── requirements.txt
└── static/
    ├── index.html
    ├── style.css
    └── app.js
```

## Prérequis

- Python 3.10 à 3.12
- Une webcam
- Chrome ou Edge
- Connexion internet au premier lancement (téléchargement du modèle MediaPipe)

## Installation et lancement

### Windows (PowerShell)

```powershell
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000
```

Si l'activation du venv est bloquée :

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

### Linux / macOS

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000
```

Ouvrir ensuite **http://localhost:8000** et autoriser l'accès à la caméra.

## Utilisation

### Coach IA
1. Choisir **Coach IA** dans la barre supérieure.
2. Sélectionner l'exercice et la caméra.
3. Se placer pour que les articulations concernées soient visibles :
   - squats et pompes : **de profil**
   - tractions : de face ou de profil
4. Réaliser l'exercice : le compteur et la qualité de chaque répétition s'affichent.
5. Cocher **Voix** pour l'annonce vocale. **Remettre à zéro** réinitialise les compteurs.

### Mini-Jeu
1. Choisir **Mini-Jeu** et le mode (**Corps entier** ou **Haut du corps**).
2. Cliquer sur **Jouer**, puis se placer au centre, bien droit, pendant le compte à rebours (calibration).
3. Éviter les obstacles et attraper les cibles pendant 40 secondes.
4. À la fin, saisir un prénom pour enregistrer le score au classement.

| Obstacle | Action à réaliser |
|----------|-------------------|
| BAISSE-TOI | Faire un squat |
| ESQUIVE / PENCHE-TOI | Se déplacer ou se pencher du côté libre |
| LÈVE LES BRAS | Lever les deux poignets au-dessus des épaules |
| Cible jaune | La toucher avec un poignet |

## Classement

Les scores sont enregistrés dans `leaderboard.json` (créé automatiquement). Seuls les scores du jour sont affichés (top 10).

## Dépannage

| Problème | Solution |
|----------|----------|
| La caméra ne démarre pas | Utiliser `http://localhost:8000` (le HTTPS est requis hors localhost) |
| Erreur d'installation de MediaPipe | Utiliser Python 3.10 à 3.12 |
| Le modèle ne se télécharge pas | Vérifier la connexion, ou placer manuellement `pose_landmarker_lite.task` dans le dossier du projet |
| Répétitions mal comptées | Vérifier le cadrage, l'éclairage, et se placer de profil pour squats et pompes |
| Jeu imprécis | Recommencer la calibration en restant immobile et centré pendant le compte à rebours |

## Technologies

Python, FastAPI, WebSockets, MediaPipe Pose Landmarker, OpenCV, NumPy, HTML / CSS / JavaScript.
