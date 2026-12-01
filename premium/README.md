# TaxiSpot AI V1.2 — Radar intelligent

## Nouvelles données intégrées

- **Open-Meteo** : température, précipitations et probabilité maximale de pluie sur les trois prochaines heures. Rafraîchissement du cache serveur toutes les 10 minutes.
- **OpenStreetMap / Overpass** : gares, hôtels et théâtres proches, rafraîchis au maximum une fois par heure par zone. Une **zone stratégique n'est pas une station taxi autorisée**, et le nombre de visiteurs n'est pas connu.
- **Indicateurs de qualité** pour chaque source : `available`, `stale`, `unavailable`. Les indisponibilités n'empêchent pas la recherche des stations officielles.
- Route API `GET /insights?lat=48.85&lon=2.35`. Les résultats peuvent varier selon les services externes.

## Android

Nouvelle section **Radar intelligent** avec la météo et la liste des pôles stratégiques avec bouton d'itinéraire, en plus des stations officielles. Recherche 5/10/20/30 km et élargissement automatique de la V1.1 conservés.

Le workflow GitHub Actions applique `premium/app_patch.py` à l'archive de référence, puis compile l'APK connecté à `https://taxiia.onrender.com`. Le nouveau patch installe automatiquement `signals.py` dans le dossier du serveur.

## Render

Si Render utilise toujours la commande de la V1.1 :

```bash
python -m zipfile -e TaxiSpot_AI_MVP.zip . && python premium/app_patch.py && python -m pip install -r taxispot_ai/backend/requirements.txt
```

il exécutera aussi les nouveaux changements. Le redéploiement doit être confirmé dans Render ; l'écriture GitHub seule ne prouve pas qu'il a réussi.

## Limitations et licences

**Aucune mesure temps réel** du nombre de taxis, des files d'attente, des arrivées de vols/trains, du trafic routier ou du nombre de clients. Les scores et CA restent hypothétiques. Les données Open-Meteo gratuites sont réservées à un usage non commercial selon leurs conditions actuelles ; prévoir un contrat adapté avant toute commercialisation. Les données OSM sont soumises à l'ODbL et aux règles de politesse de l'API Overpass, sans SLA. Le GPS et les alertes ne sont pas garantis en arrière-plan.

