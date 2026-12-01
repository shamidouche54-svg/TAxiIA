# TaxiSpot AI Premium v1.1

La branche `main` conserve le ZIP original. Le workflow GitHub Actions extrait le projet puis applique `premium/app_patch.py` **avant** de compiler.

## Nouveautés
- Thème sombre émeraude, cartes de stations plus lisibles, boutons de navigation.
- Rayons 5, 10, 20, 30 km et élargissement automatique.
- Suppression du bandeau DEBUG.
- Résultats classés et recettes **explicitement hypothétiques**, non issues d'une prévision temps réel.

## Compilation
Ouvrir **Actions → Build TaxiSpot Android Premium**. Le résultat est dans l'artifact **TaxiSpot-Android-Premium**, fichier `app-debug.apk` (signature de test, non destiné à une publication Play Store).

## Serveur Render déjà existant
L'APK vise `https://taxiia.onrender.com`. Le serveur doit aussi accepter `radius` jusqu'à 30 km. L'ancien backend accepte seulement 5 km.

Sur Render, dans **Settings → Build Command**, pour le service Python existant :
```bash
python -m zipfile -e TaxiSpot_AI_MVP.zip . && python premium/app_patch.py && python -m pip install -r taxispot_ai/backend/requirements.txt
```
**Start Command** :
```bash
cd taxispot_ai/backend && python -m uvicorn main:app --host 0.0.0.0 --port $PORT
```
Puis **Manual Deploy → Deploy latest commit**. Le script de patch ne remplace jamais les données officielles ; les stations restent exclusivement issues du jeu de données de la Ville de Paris.

## Limites
- Couverture : stations *recensées par la Ville de Paris*, pas toutes les stations d'Île-de-France.
- Pas de demande en temps réel, ni nombre de taxis, ni trafic routier live.
- Alertes locales lorsque l'application est au premier plan ; aucune garantie en arrière-plan.
- Scores / CA / attentes : estimations illustratives.
- Les stations ne sont pas un permis automatique de stationner ou de prendre en charge.
