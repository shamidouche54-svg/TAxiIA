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


## V1.4 — Itinéraires réels et détection de bouchons

Le service `GET /route-recommendations?lat=48.8566&lon=2.3522&radius=5` calcule, pour **au plus 10 stations sélectionnées**, les routes depuis la position GPS vers chaque station via **TomTom Routing Calculate Route**. Le calcul inclut :

- `route_duration_min` : durée de conduite TomTom estimée avec circulation actuelle.
- `free_flow_duration_min` : référence sans congestion renvoyée par TomTom.
- `traffic_delay_min` : écart positif entre les deux.
- `road_distance_km` : distance réellement calculée sur le réseau routier.
- `traffic_level` : `light`, `moderate`, `heavy` (classification locale des ralentissements).
- `routing_status` : `live`, `unavailable` ou `needs_configuration`.
- `ranking_basis` : méthode de classement visible et vérifiable.

La clé `TOMTOM_API_KEY` déjà renseignée dans Render est réutilisée. **La clé doit autoriser l'API TomTom Routing**, distincte de l'API Traffic Flow. En cas d'erreur 403, de quota atteint ou de timeout, le système conserve le classement hypothétique avec un statut explicite ; aucun faux temps de trajet live n'est inventé.

Le serveur met en cache les itinéraires pendant environ 150 secondes, limite la sélection à 10 stations maximum et exécute au plus 4 requêtes simultanées pour limiter coûts et délais. Il calcule la recette horaire illustrative en remplaçant seulement le temps de trajet à vide par la durée TomTom réelle ; **attente, recette de la course, demande et chances d'obtenir un client restent des hypothèses non apprises**.

L'application Android ajoute la durée réelle du trajet, la distance routière et les minutes de congestion à la fiche de station. Les alertes ne sont envoyées que lorsque le nouveau meilleur choix dispose d'un itinéraire TomTom disponible, améliore le CA horaire *simulé* de 20 % et d'au moins 8 €/h, et si 15 minutes se sont écoulées depuis la dernière alerte. Elles fonctionnent uniquement pendant que l'application et le service sont actifs au premier plan.

Sur Render, la **commande de build existante** reste valable : `premium/app_patch.py` applique maintenant automatiquement aussi le patch V1.4. Redéployer la dernière révision GitHub. Vérifier `/route-recommendations` et les statuts de routage dans la réponse.

Documentation TomTom : https://docs.tomtom.com/routing-api/documentation/tomtom-maps/v1/calculate-route . Les appels Routing sont soumis aux quotas et à la tarification du compte TomTom.


## V1.5 — Radar SNCF / RER et détection de grappes d'arrivées

Nouvelle API `GET /rail-pulse?lat=48.8566&lon=2.3522` et nouvel écran **Radar SNCF / RER** dans Android : prochaines arrivées, minutes restantes, ligne, fraîcheur et regroupement des trains attendus dans les 25 minutes. Les périodes d'arrivée sont des **signaux de fréquentation potentielle**, jamais un comptage de voyageurs ni un chiffre d'affaires garanti.

### SNCF / Navitia — découverte automatique des gares

Ajouter `SNCF_API_KEY` dans **Render → Environment**, avec un jeton obtenu via l'[API SNCF](https://numerique.sncf.com/startup/api/). Si `SNCF_STOP_AREAS` n'est pas renseigné, TaxiSpot utilise l'API SNCF Navitia `/coverage/sncf/coords/{lon};{lat}/places_nearby` pour identifier les gares proches, puis consulte leurs `/arrivals`. Si l'API SNCF ne couvre pas une gare RER, aucune donnée fictive ne la remplace. Au besoin, des gares cibles peuvent être définies par `SNCF_STOP_AREAS` avec des IDs réellement retournés par l'API.

### RER / IDFM PRIM

Ajouter sur Render `PRIM_API_KEY` et une variable `PRIM_STOP_REFS`, sous forme de JSON contenant les MonitoringRef **officiels** des arrêts à suivre. Exemple de format uniquement (identifiants à remplacer par des valeurs réelles) :

```json
[{"name":"Ma gare RER","ref":"STIF:StopPoint:Q:IDENTIFIANT_REEL:","lat":48.85,"lon":2.35}]
```

La plateforme IDFM explique comment obtenir ces identifiants dans le [référentiel officiel des arrêts](https://prim.iledefrance-mobilites.fr/aide-et-contact/documentation/prise-en-main-des-api/prise-en-main-des-api-prochains-passages/identification-des-objets). Les prochains passages PRIM ne sont pas un comptage des sorties de voyageurs. L'accès temps réel ne couvre pas forcément tous les arrêts.

### Fonctionnement

- Interrogation des flux SNCF et PRIM en parallèle ; cache 2 minutes des arrivées et 30 minutes pour les identifiants de gares découverts.
- Horaires normalisés en Europe/Paris, regroupement des événements à venir dans une fenêtre de 45 minutes.
- Affichage de `needs_configuration`, `no_stations`, `unavailable` ou `stale` lorsque les informations manquent.
- Pas de surpondération automatique des stations de taxi par le nombre de trains ; cela demandera des données d'occupation et de conversion en courses.
- Interface Android actualisée pendant le service, sans notifications garanties en arrière-plan.

**La commande Render existante reste inchangée** : `premium/app_patch.py` applique maintenant automatiquement aussi le patch V1.5. Redéployer la dernière révision GitHub. Les clés restent dans Render, jamais dans l'APK ni dans le dépôt public.

## V1.6 — Événements parisiens et sorties possibles

**Source publique sans clé API** : [Ville de Paris — Que Faire à Paris](https://opendata.paris.fr/explore/dataset/que-faire-a-paris-/information/), licence ODbL. La route `GET /paris-events?lat=48.8566&lon=2.3522` récupère les événements annoncés, leurs coordonnées et leurs horaires d'occurrence. Cache serveur 15 minutes ; au plus 300 résultats consultés, 12 événements exposés, 3 itinéraires TomTom calculés.

L'application Android intègre une section **Sorties & événements**, avec : titre, lieu, distance, heure de fin annoncée, minutes avant la fin et durée routière TomTom lorsque le service répond. Un bouton de navigation ouvre le trajet externe. Les événements affichés sont des concerts, spectacles, salons/expositions ou événements sportifs, avec priorité aux fins prévues dans les 75 prochaines minutes.

**Précautions** : la Ville ne publie pas de comptage de spectateurs sortants, de demande taxi ni de capacité effective. L'heure de fin publiée peut varier. Les événements récurrents sont filtrés selon leurs **occurrences** : aucune sortie n'est extrapolée à partir d'une simple date globale de fin d'exposition. Agenda non exhaustif, notamment pour certains grands événements privés et les sites hors Paris. Les résultats sont informatifs, sans autorisation de stationner hors emplacements réglementaires.

**Render** : aucune nouvelle clé n'est requise. L'ancienne commande de build qui exécute `python premium/app_patch.py` installe automatiquement V1.6. Redéployer le dernier commit pour rendre `/paris-events` accessible. Le client Android a besoin du nouvel APK. Les appels TomTom réutilisent `TOMTOM_API_KEY` avec quotas du compte.



## V2 — Design map-first, composants Flutter réutilisables

Nouvelle interface Android appliquée via `premium/design_patch.py` après tous les patches métier. Le code de présentation commun est conservé dans `premium/ui/taxi_components.dart`, copié automatiquement vers `taxispot_ai/mobile/lib/taxispot_ui/taxi_components.dart` au build. Aucun backend ni contrat API n'est modifié.

### Hiérarchie de l'écran

1. Carte OpenStreetMap **plein écran**, GPS et stations officielles, avec sélection d'une station sur la carte sans déclencher immédiatement la navigation. Les événements affichent leurs repères lorsque l'onglet « Événements » est sélectionné.
2. En-tête compact « TaxiSpot AI », rafraîchissement, bascule jour/nuit et commandes de service et d'alertes avec surfaces tactiles d'au moins 48 points pour les boutons d'action.
3. **Panneau inférieur glissant** : position initiale compacte (30 %), crans intermédiaire (60 %) et étendu (92 %), navigable par défilement. Recommandation principale, durée TomTom seulement si disponible, CA simulé explicitement, fiabilité limitée et heure de MAJ. Bouton « Naviguer » prioritaire, recherche accessible au bas de l'écran.
4. Divulgation progressive en trois sections : **Stations** (rayon 5/10/20/30 km, autoélargissement, liste et raccourcis aéroports), **Événements** (agenda parisien, lieux de proximité), **Données** (TomTom, météo, SNCF, RER, aéroports, indice exploratoire et signalements volontaires des taxis).

### Robustesse et ergonomie

Les statuts `live`, `stale`, `unavailable`, `needs_configuration` sont traduits en messages courts ; aucune mesure d'affluence inventée. Deux présentations, jour et nuit, avec palette sobre turquoise/ardoise. Les destinations et la recherche restent utilisables au toucher à l'arrêt ; éviter toute manipulation prolongée en conduisant. L'état de chargement, l'absence de stations, l'absence d'agenda et les sources non configurées sont visibles.

### Points à vérifier manuellement

La compilation CI et l'analyse Flutter ne remplacent pas une validation visuelle sur plusieurs tailles d'appareils Samsung : tester petites hauteurs d'écran, très grandes polices, clavier de recherche, rotation, permissions GPS, fonctionnement au volant **uniquement à l'arrêt**, et contraste réel des tuiles cartographiques (OpenStreetMap reste clair même en mode nuit). Les alertes ne sont pas garanties en tâche de fond. Il n'y a pas de mode hors-ligne cartographique garanti.

Les API SNCF, PRIM et Aviationstack restent dépendantes de leurs configurations. Aucun trafic ou nombre de taxis n'est inventé.


## V2.1 — Carte type navigation lisible (inspirée de la référence, sans copie)

Le fond cartographique passe à **OpenStreetMap France** (`https://a.tile.openstreetmap.fr/osmfr/{z}/{x}/{y}.png`), rendu francophone avec routes et noms de rues détaillés. Attribution obligatoire : `© OpenStreetMap contributors` et `Fond © OpenStreetMap France` visibles sur la carte. La carte ne montre **pas** de trafic routier fictif ni de présence de taxis non mesurée.

Les icônes TaxiSpot sont originales et distinctes : station officielle turquoise, station sélectionnée vert menthe, événement publié terracotta, POI issu d'OpenStreetMap ardoise et position GPS bleue. Au maximum 65 marqueurs de stations sont affichés pour limiter l'encombrement visuel ; la liste complète reste dans le panneau. Les événements et POI apparaissent dans le contexte « Événements ». Deux boutons de zoom et une petite légende sont superposés à la carte, le panneau rétractable et la recherche restent inchangés.

Les nouveaux composants sont générés depuis `premium/ui/map_pins.dart` vers `taxispot_ai/mobile/lib/taxispot_ui/map_pins.dart`. Aucun token de cartographie n'est requis pour ce rendu. En cas de production à trafic élevé, prévoir un fournisseur de tuiles avec contrat/quotas adaptés au lieu de s'appuyer indéfiniment sur une infrastructure communautaire. CARTO Voyager demande désormais une clé dédiée ; il n'est pas activé silencieusement. La carte de jour reste claire, y compris si l'interface est en mode nuit ; une carte de nuit native requiert un fournisseur/style distinct.


## V2.2 — Trafic TomTom réel sur la carte + pistes estimées

Cette version conserve les services V1.1–V2.1 et ajoute une couche de trafic TomTom **uniquement lorsque la source répond**. L'API TomTom Raster Traffic Flow (style \`relative0\`) fournit des PNG transparents pour les ralentissements et les fermetures, appliqués sur OpenStreetMap France sans modifier les couleurs de fond, ni inventer du trafic.

### Routes ajoutées sur Render

- \`GET /traffic/status?lat=48.8566&lon=2.3522\` : vérifie réellement qu'une tuile TomTom est accessible depuis le serveur et retourne \`live\`, \`needs_configuration\`, \`auth_error\`, \`rate_limited\` ou \`unavailable\`. **Le statut live confirme l'accessibilité de la tuile testée, pas la vérification exhaustive de toutes les rues.**
- \`GET /traffic/tiles/{z}/{x}/{y}.png\` : proxy serveur sécurisé du service TomTom \`/traffic/map/4/tile/flow/relative0\` (zoom 10 à 18, zone Paris/Île-de-France). Le secret \`TOMTOM_API_KEY\` est conservé dans Render. Une réponse indisponible renvoie un statut HTTP d'erreur, jamais une image simulée.

Le proxy ne propose pas de destination TomTom arbitraire, vérifie les limites géographiques, limite le cache à 90 secondes et borne le nombre d'appels. Une limite indicative est définie par \`TAXISPOT_TRAFFIC_TILE_DAILY_LIMIT\` (par défaut **1 800** appels TomTom par jour et par instance ; modifiable), plus un plafond de 90 requêtes amont par minute et par instance. Ces limites applicatives en mémoire ne remplacent pas des quotas fournisseur ou un contrôleur de trafic de production ; chaque ouverture de carte peut consommer plusieurs tuiles. Il faut vérifier que le produit **TomTom Traffic Tiles** est activé pour la clé existante ; **TomTom Traffic Flow Segment et Routing n'impliquent pas nécessairement l'accès aux tuiles raster**.

Sources : [Documentation officielle Traffic Raster Flow Tiles](https://docs.tomtom.com/traffic-api/documentation/tomtom-maps/v1/traffic-flow/raster-flow-tiles). Les crédits TomTom et OpenStreetMap restent visibles.

### Dans Android

- Le bouton « Trafic TomTom » permet d'afficher/masquer la surcouche ; elle ne s'affiche qu'après une **vérification réelle positive**. Si la clé, la connexion ou le quota fait défaut, l'interface indique clairement le problème.
- Les trois premières **stations recommandées par la logique existante** sont affichées comme « 1 / 2 / 3 EST. » avec leur **score heuristique**, et non comme demande ou clients mesurés. Une option les masque et restaure les marqueurs classiques. Les autres stations, GPS, événements, POI, recherche, panneau, mode jour/nuit et navigation sont conservés.
- L'heure de vérification des tuiles et le statut fournisseur apparaissent près de la carte. La fiabilité de la demande reste **faible** sans courses historiques et la recette horaire demeure simulée ; les vrais temps de route ne rendent pas les prévisions de clients réelles.
- La couche trafic peut se rafraîchir lors des mises à jour du service et de l'action manuelle « Actualiser », mais n'est pas une carte de circulation garantie hors ligne.

### Fichiers V2.2
- \`premium/traffic_tiles.py\` : proxy TomTom, statut, protection de clé et quota local.
- \`premium/ui/traffic_widgets.dart\` : badges d'opportunité « EST. » et états du trafic.
- \`premium/v22_patch.py\` : intégration FastAPI + Flutter après les patches existants.
- \`premium/app_patch.py\` : chaîne de build V2.2.
- \`premium/test_traffic_tiles.py\` et workflow GitHub Actions : tests d'erreurs, clé absente, contrôle PNG, quota de base.

**Déploiement :** garder la commande de build Render existante (qui exécute \`premium/app_patch.py\`), puis redéployer le commit \`main\`. Installer le nouvel APK Android depuis les artifacts GitHub Actions après un build réussi. Tester \`/traffic/status\` ; ne pas supposer que le rendu est actif tant que le serveur Render n'a pas été mis à jour et que \`live\` n'est pas confirmé.


## V2.3 — Correction du chargement cartographique

- Fond OpenStreetMap standard prioritaire, repli sur le serveur OSM France en cas d'erreur HTTP (un ralentissement sans erreur ne déclenche pas automatiquement le repli).
- \`panBuffer: 0\` sur le fond et le trafic : charge uniquement les tuiles dans l'écran, sans précalcul inutile hors écran.
- Les tuiles TomTom sont plafonnées à une résolution Z15 (agrandies au-delà) pour réduire les appels au proxy Render, avec un cache serveur/navigateur cohérent de 90 secondes.
- Suppression du paramètre \`?v=...\` dans les URLs TomTom pour permettre une meilleure réutilisation des tuiles.
- Aucune estimation de trafic n'est ajoutée à la place du fournisseur ; si TomTom est indisponible, seul le fond OSM apparaît.

Ce correctif diminue les requêtes et rend le fond prioritaire, sans garantie de temps de chargement sur une connexion réseau très lente. Le serveur OSM public doit être utilisé conformément à sa politique de cache/usage ; une offre cartographique dédiée sera préférable en cas de déploiement commercial ou de forte fréquentation.
