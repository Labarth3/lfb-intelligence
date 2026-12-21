# Les pompiers de Londres arrivent-ils à temps ?

![Bannière du projet](docs/img/banner.png)

**En bref :** j'ai analysé 15 ans d'interventions des pompiers de Londres (la *London Fire Brigade*, ou LFB) pour comprendre pourquoi ils mettent parfois plus de 6 minutes à arriver, et ce qui pourrait être fait pour s'améliorer. J'ai ensuite automatisé le suivi : un programme récupère plusieurs fois par jour les dernières données publiques et recalcule les indicateurs, sans intervention humaine.

| Je veux… | Où aller |
| --- | --- |
| Lire les résultats, sans technique | [Le rapport interactif](https://labarth3.github.io/lfb-intelligence/) |
| Voir le détail chiffré des recommandations | [Le rapport enrichi](https://labarth3.github.io/lfb-intelligence/enhanced-report.html) |
| Voir les casernes sur une carte | [Carte des casernes](https://labarth3.github.io/LFB-Map/) · [Carte densité et casernes](https://labarth3.github.io/LFB_London_Density_Heatmap/) |
| Comprendre le code | [La partie technique](#partie-technique) plus bas |

---

## Le contexte

La London Fire Brigade est l'un des plus grands services d'incendie au monde : une centaine de casernes pour près de 9 millions d'habitants. Son objectif est que **le premier camion arrive en moins de 6 minutes** après l'appel.

La LFB publie librement le détail de chacune de ses interventions depuis 2009. Ce projet utilise ces données : **2,67 millions de sorties de camions**, avec pour chacune l'heure de l'appel, le quartier, la caserne de départ et les temps de trajet.

Le projet a été réalisé pendant ma formation **Data Analyst chez DataScientest** (février 2026, équipe de 4 personnes), puis je l'ai prolongé seul avec la partie automatisée.

## Ce que j'ai trouvé

| Ce qu'on mesure | Résultat |
| --- | --- |
| Temps moyen pour arriver sur place | **5 min 54 s** |
| Interventions où l'objectif des 6 minutes est tenu | **60 %** (4 sur 10 arrivent en retard) |
| Part des appels qui sont de fausses alarmes | **52 %**, soit environ 39 millions de livres par an |
| Écart entre le centre de Londres et la périphérie | **48 secondes** de plus en périphérie |

**Les quatre leçons principales :**

1. **Le retard vient surtout de la route.** Le trajet représente environ 78 % du temps total. Ce qui compte le plus, c'est donc la distance entre la caserne et l'incident, pas la rapidité des pompiers à partir.
2. **Les fausses alarmes mobilisent énormément de moyens.** Plus d'un appel sur deux. Elles sont plus fréquentes dans les quartiers défavorisés, probablement parce que les systèmes d'alarme y sont plus anciens.
3. **La périphérie est désavantagée par construction.** Les casernes y sont plus espacées : aucune organisation interne ne peut compenser cette distance.
4. **Les embouteillages pèsent lourd.** Aux heures de pointe, il faut compter 25 à 45 secondes de plus.

**Un constat surprenant :** en 2014, Londres a fermé 10 casernes pour faire des économies. Or ces casernes étaient parmi les plus rapides (5,2 minutes en moyenne, contre 5,9 pour celles restées ouvertes).

À partir de ces constats, je propose **six actions chiffrées** (camions mobiles en périphérie, double vérification des alarmes, itinéraires tenant compte du trafic…) qui pourraient faire passer le taux de réussite de **60 % à 72 %** d'ici 2030. Tout est détaillé dans le [rapport enrichi](https://labarth3.github.io/lfb-intelligence/enhanced-report.html).

## Comment fonctionne le suivi automatique

```
  Données publiques             Programme (pipeline.py)          Résultats
 ─────────────────────        ─────────────────────────        ─────────────────────
  Pompiers de Londres  ──┐
  Météo (Met Office)   ──┤──▶  récupère, nettoie,        ──▶   indicateurs à jour
  Trafic (TfL)         ──┤     calcule les indicateurs         sur le site et Notion
  Population (ONS)     ──┘
```

Toutes les 6 heures, GitHub lance automatiquement le programme. Il :

1. **récupère** le dernier fichier publié par les pompiers de Londres, ainsi que la météo, le trafic et la population de chaque quartier ;
2. **calcule** les indicateurs du dernier mois disponible : temps moyen, part des interventions sous 6 minutes, quartiers les plus lents, évolution sur 12 mois ;
3. **publie** les résultats sur le site du projet et, si c'est configuré, dans un tableau de bord Notion.

Si une source ne répond pas, le programme utilise une valeur de secours au lieu de s'arrêter.

## Ma contribution dans l'équipe

- Préparation des données récentes (2021 à 2025), dont le format avait changé.
- Assemblage de tous les fichiers de 2009 à 2025 en un seul jeu cohérent.
- **Croisement des deux sources** : les incidents (ce qui s'est passé) et les mobilisations (quels camions sont partis, et en combien de temps). C'est cette étape qui rend possible toute l'analyse.
- Vérification de la qualité des données par des graphiques.
- Tableau de bord Power BI sur l'activité opérationnelle.
- Seul ensuite : le suivi automatique, les rapports interactifs et les cartes.

## Petit lexique

| Mot | Signification |
| --- | --- |
| **LFB** | London Fire Brigade, les pompiers de Londres |
| **Borough** | Arrondissement de Londres (il y en a 33) |
| **Mobilisation** | Le départ d'un camion vers un incident. Un incident peut en mobiliser plusieurs. |
| **Temps de réponse** | Temps entre l'appel et l'arrivée du premier camion sur place |
| **Inner / Outer London** | Le centre de Londres / la périphérie |
| **Pipeline** | Programme qui enchaîne automatiquement récupération, nettoyage et calcul des données |
| **API** | Adresse web qui fournit des données à un programme plutôt qu'à un humain |

---

## Partie technique

### Contenu du dépôt

```
├── pipeline.py                 Le programme principal : collecte, calculs, export
├── notion_sync.py              Publication des indicateurs dans Notion
├── requirements.txt            Bibliothèques Python nécessaires
├── .env.template               Modèle de fichier pour les clés d'accès
├── notebooks/
│   └── 01_fusion_incidents_mobilisations.ipynb   Croisement des deux sources (Google Colab)
├── docs/                       Le site : rapports interactifs et visuels
└── .github/workflows/
    └── lfb_pipeline.yml        Lancement automatique toutes les 6 heures
```

### Lancer le projet sur son ordinateur

Il faut Python 3.11 ou plus récent.

```bash
git clone https://github.com/Labarth3/lfb-intelligence.git
cd lfb-intelligence
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.template .env          # facultatif : y mettre ses clés d'accès

python pipeline.py             # lance tout
python pipeline.py --source weather   # une seule source
python pipeline.py --dry-run   # récupère sans rien enregistrer
```

Les résultats sont écrits dans `output/dashboard_data.json`, l'historique dans `data/lfb_live.db` (SQLite) et le journal dans `logs/`.

### Détail des calculs

- **Source LFB** : le programme lit le catalogue du [London Datastore](https://data.london.gov.uk/dataset/london-fire-brigade-mobilisation-records), choisit le fichier le plus récent (CSV ou Excel), ne le télécharge que s'il a changé, puis travaille sur les 30 derniers jours publiés.
- **Seuil des 6 minutes** : mesuré sur le premier camion arrivé (`PumpOrder = 1`), comme dans les rapports officiels de la LFB.
- **Indicateurs** : moyenne, médiane et 90e centile du temps de réponse, part sous 6 minutes, temps de trajet et de départ, quartiers les plus lents, tendance mensuelle, répartition des types d'incidents.
- **Population** : recensement 2021 de l'ONS (tables TS001 et TS006) via l'API [Nomis](https://www.nomisweb.co.uk/sources/census_2021_ts).
- **Valeurs de secours** : moyennes saisonnières pour la météo, heure de la journée pour le trafic, copie des chiffres officiels du recensement.

### Clés d'accès pour le lancement automatique

Toutes sont facultatives. À ajouter dans **Settings → Secrets and variables → Actions → New repository secret** :

| Nom | À quoi ça sert | Où l'obtenir |
| --- | --- | --- |
| `MET_OFFICE_API_KEY` | Météo en direct | [datahub.metoffice.gov.uk](https://datahub.metoffice.gov.uk), API *Site Specific*, gratuite |
| `TFL_APP_KEY` | Plus d'appels autorisés vers l'API trafic | [api-portal.tfl.gov.uk](https://api-portal.tfl.gov.uk) |
| `NOTION_API_KEY` | Publication dans Notion | [notion.so/my-integrations](https://www.notion.so/my-integrations), puis partager la page avec l'intégration |
| `NOTION_DASHBOARD_PAGE_ID` | Page Notion à mettre à jour | Identifiant à la fin de l'adresse de la page |

### Sources

- Pompiers de Londres : [incidents](https://data.london.gov.uk/dataset/london-fire-brigade-incident-records) et [mobilisations](https://data.london.gov.uk/dataset/london-fire-brigade-mobilisation-records), London Datastore, licence Open Government
- Met Office DataHub (météo), TfL Unified API (trafic), ONS recensement 2021 (population), indice de défavorisation IMD 2019, rapport d'inspection HMICFRS 2024

Les fichiers de données bruts (plusieurs Go) ne sont pas stockés dans le dépôt.

### Limites et prochaines étapes

- Les pompiers publient leurs données avec environ un mois de décalage : les indicateurs décrivent le dernier mois disponible, pas la journée en cours.
- L'analyse décrit le passé. Prochaine étape : prédire le temps de réponse selon la météo, le trafic, le quartier et l'heure, et repérer à l'avance les probables fausses alarmes.

### Outils

Python (pandas, NumPy, SciPy) · SQLite · Power BI / DAX · Chart.js · Leaflet · GitHub Actions · API Notion

## Projets liés

- [LFB-Map](https://github.com/Labarth3/LFB-Map) : carte des 113 casernes, dont les 10 fermées en 2014
- [LFB London Density Heatmap](https://github.com/Labarth3/LFB_London_Density_Heatmap) : densité de population par quartier croisée avec les casernes

---

**Rayan Belharat** · Data Analyst
