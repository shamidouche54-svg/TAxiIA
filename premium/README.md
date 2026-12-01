# TaxiSpot AI V1.3 — Flux de mobilité et radar de marché

## Intégration effectuée

Le serveur dispose de `GET /market?lat=48.85&lon=2.35&station_id=... ` et de `POST /market/taxi-observation`. Android présente **INTELLIGENCE MARCHÉ**, les statuts de chaque source, la vitesse TomTom à proximité, les gares SNCF suivies, les résultats CDG/Orly, l'indice de contexte et les observations de taxis. La V1.2 (météo, lieux stratégiques) reste intacte.

La commande Render déjà en place applique automatiquement la V1.3 :

```bash
python -m zipfile -e TaxiSpot_AI_MVP.zip . && python premium/app_patch.py && python -m pip install -r taxispot_ai/backend/requirements.txt
```

**Important :** Les fournisseurs restent en état `needs_configuration` tant que les clés et identifiants nécessaires ne sont pas présents sur Render. Ce n'est pas une panne. Après les avoir ajoutés dans **Render → Environment**, redéployer le service ; ne jamais publier les clés dans GitHub ni dans l'APK.

## Variables d'environnement Render

| Variable | Contenu | Fonction |
| --- | --- | --- |
| `TOMTOM_API_KEY` | clé TomTom Developer | vitesse réelle du tronçon routier le plus proche |
| `SNCF_API_KEY` | clé API SNCF / Navitia | arrivées ferroviaires |
| `SNCF_STOP_AREAS` | JSON de gares suivies, IDs Navitia réels | sélection des gares SNCF |
| `PRIM_API_KEY` | clé API PRIM IDFM | prochains passages RER / réseau IDFM |
| `PRIM_STOP_REFS` | JSON avec MonitoringRef PRIM réels | sélection des points d'arrêt IDFM |
| `AVIATIONSTACK_API_KEY` | clé Aviationstack, forfait autorisant /flights | arrivées CDG / ORY |
| `TAXI_REPORT_KEY` | mot de passe long généré par toi et conservé dans Render | signalements volontaires des taxis |

Format attendu pour les listes d'arrêts, **exemple de structure, identifiants à remplacer par les valeurs officielles** :

```json
SNCF_STOP_AREAS=[{"name":"Gare choisie","id":"ID_NAVITIA_OFFICIEL","lat":48.88,"lon":2.35}]
PRIM_STOP_REFS=[{"name":"Arrêt choisi","ref":"MONITORING_REF_OFFICIEL","lat":48.88,"lon":2.35}]
```

Les valeurs fictives ci-dessus ne doivent pas être utilisées telles quelles. Sans stations associées, la clé seule ne suffit pas à afficher les arrêts.

## Provenance et limites

- **Trafic TomTom :** état d'un segment routier voisin, pas l'ETA de l'itinéraire jusqu'à la station. Cache 3 minutes.
- **SNCF Navitia :** horaires d'arrivées de trains, parfois théoriques selon `data_freshness`. Cache 2 minutes. Aucun nombre de voyageurs.
- **IDFM PRIM :** prochains passages prévus à un arrêt ; ce ne sont pas nécessairement des arrivées de voyageurs. Cache 2 minutes.
- **Aviationstack :** liste des vols déclarés à CDG/Orly, pas le nombre de passagers ou de taxis disponibles. Cache 5 minutes. Selon le plan l'API peut refuser l'accès.
- **Signalements chauffeurs :** une observation manuelle du nombre de taxis visibles (0–80) par chauffeur, conservée 30 minutes. Moyenne médiane affichée, **non vérifiée, non exhaustive**, en mémoire volatile du serveur. L'authentification par clé est nécessaire ; éviter le partage d'une clé avec des tiers.
- **Indice de demande :** formule explicable tenant compte des signaux disponibles. **Ce n'est pas encore une IA entraînée sur les courses réelles.** Le niveau de confiance doit rester limité tant qu'aucune donnée de résultats (courses, attente, CA, contexte) ne permet un apprentissage contrôlé.

Un statut `needs_configuration`, `unavailable` ou `stale` ne devient jamais un chiffre inventé. Les API externes ont leurs propres tarifs et licences. La version gratuite Open-Meteo utilisée en V1.2 est soumise à une restriction d'usage commercial.

## Endpoints et tests

- `/health` — santé du serveur.
- `/insights` — météo et pôles stratégiques V1.2.
- `/market` — flux authentifiés et indice exploratoire.
- `/market/taxi-observation` — POST JSON `station_id`, `observed_taxis`, `reporter_id` ; HTTP header `X-Report-Key`.

GitHub Actions lance les tests Python et l'analyse Flutter puis compile `app-debug.apk` dans **TaxiSpot-Android-Premium**. Les clés restent exclusivement sur Render.

Sources de référence : https://doc.navitia.io/ ; https://prim.iledefrance-mobilites.fr ; https://docs.tomtom.com/traffic-api/ ; https://aviationstack.com/documentation .
