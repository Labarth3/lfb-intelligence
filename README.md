# LFB Intelligence — Temps de réponse de la London Fire Brigade

![Bannière du projet](docs/img/banner.png)

Analyse de **15 ans de données opérationnelles** de la London Fire Brigade (2009–2026, **2,67 M de mobilisations × 62 variables**), croisée avec 6 sources externes, puis industrialisée en **pipeline automatisé** (Python + GitHub Actions) qui rafraîchit les indicateurs toutes les 6 heures.

Projet réalisé dans le cadre du bootcamp **Data Analyst DataScientest** (promo fév. 2026, équipe de 4), puis prolongé seul en plateforme de suivi.
Ma contribution dans l'équipe : préparation des mobilisations récentes, concaténation des fichiers 2009–2025, **fusion incidents × mobilisations**, validation par la visualisation et dashboard Power BI opérationnel.

**[Voir le rapport interactif](docs/index.html)** · [Rapport enrichi (carte, simulateur, ROI)](docs/enhanced-report.html)

---

## Problématique

> Comment exploiter les données historiques de la LFB pour comprendre les dynamiques des incidents, les temps d'intervention et les disparités géographiques de Londres, et en tirer des leviers d'amélioration chiffrés ?

## Chiffres clés

| Indicateur | Valeur |
| --- | --- |
| Temps de réponse moyen | **5 min 54 s** (dont 4 min 35 de trajet) |
| Interventions sous le seuil des 6 min | **60 %** |
| Part de fausses alarmes | **52 %** des appels, soit ~£39 M/an |
| Écart Inner / Outer London | **48 secondes** |
| Effet de la réforme 2014 | casernes fermées : 5,2 min / 72 % SLA, contre 5,9 min / 62 % pour celles restées ouvertes |

## Principaux enseignements

1. **Le trajet représente ~78 % du délai.** Le seuil des 6 minutes dépend surtout de la géographie (position des casernes), pas des process internes.
2. **Les fausses alarmes pèsent lourd** : corrélation R² = 0,48 avec l'indice de précarité (IMD), piste des systèmes d'alarme vieillissants dans le logement social.
3. **Outer London est structurellement hors seuil** : le problème est d'infrastructure, pas d'organisation.
4. **Le trafic est le facteur externe le plus corrélé** (R² = 0,73 avec les données TfL) : +25 à 45 s aux heures de pointe.

Six recommandations chiffrées (unités mobiles, protocole fausses alarmes, dispatch tenant compte du trafic…) visent un passage de **60 % à 72 %** de conformité d'ici 2030. Le détail est dans le [rapport enrichi](docs/enhanced-report.html).

---

## Architecture

```
LFB Datastore   Met Office   TfL API   ONS (Nomis)
      ↓              ↓          ↓         ↓
   ─────────────────────────────────────────
            pipeline.py  (ETL Python)
   ─────────────────────────────────────────
            ↓                     ↓
   output/dashboard_data.json   data/lfb_live.db (SQLite)
            ↓                     
   Site GitHub Pages        →   notion_sync.py → Notion
```

GitHub Actions lance le pipeline toutes les 6 heures, publie le rapport et les données fraîches sur la branche `gh-pages`, et met à jour un tableau de bord Notion si les clés sont configurées.

Chaque source a un **mode dégradé** : sans clé ou sans réseau, le pipeline bascule sur une estimation (moyennes saisonnières pour la météo, heure de la journée pour le trafic, copie locale du recensement 2021 pour la démographie). Il ne plante donc jamais faute d'API.

## Structure du dépôt

```
├── pipeline.py                 ETL : collecte, KPIs, cache, SQLite, JSON
├── notion_sync.py              Publication du tableau de bord dans Notion
├── requirements.txt
├── .env.template               Variables d'environnement à copier en .env
├── notebooks/
│   └── 01_fusion_incidents_mobilisations.ipynb   Fusion et data quality (Colab)
├── docs/                       Site publié (rapport interactif + visuels)
└── .github/workflows/
    └── lfb_pipeline.yml        Exécution planifiée toutes les 6 h
```

## Lancer en local

```bash
git clone https://github.com/Labarth3/lfb-intelligence.git
cd lfb-intelligence
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.template .env          # puis renseigne tes clés (facultatif)

python pipeline.py             # run complet
python pipeline.py --source weather   # une seule source
python pipeline.py --dry-run   # collecte sans rien écrire
python notion_sync.py --page-id <id_de_page>   # synchro Notion
```

Les sorties sont écrites dans `output/`, `data/` et `logs/` (ignorés par git).

## Configuration des secrets (GitHub Actions)

Dans **Settings → Secrets and variables → Actions → New repository secret** :

| Secret | Obligatoire | Où l'obtenir |
| --- | --- | --- |
| `MET_OFFICE_API_KEY` | non (recommandé) | [datahub.metoffice.gov.uk](https://datahub.metoffice.gov.uk), API *Site Specific*, offre gratuite |
| `TFL_APP_KEY` | non | [api-portal.tfl.gov.uk](https://api-portal.tfl.gov.uk), produit *500 Requests per min* |
| `NOTION_API_KEY` | non | [notion.so/my-integrations](https://www.notion.so/my-integrations), puis partager la page avec l'intégration |
| `NOTION_DASHBOARD_PAGE_ID` | avec Notion | identifiant de la page Notion à mettre à jour |

## Données

- [LFB Incident Records](https://data.london.gov.uk/dataset/london-fire-brigade-incident-records) et [Mobilisation Records](https://data.london.gov.uk/dataset/london-fire-brigade-mobilisation-records), London Datastore (Open Government Licence)
- Met Office DataHub, TfL Unified API, ONS Census 2021, London IMD 2019, rapport HMICFRS 2024

Les fichiers bruts (plusieurs Go) ne sont pas versionnés.

## Ce que calcule le pipeline

- **Données LFB** : le pipeline interroge l'API du London Datastore, repère le dernier fichier publié (mobilisations depuis 2025, incidents depuis 2024, mis à jour chaque mois), le télécharge seulement si son hash a changé, puis calcule les KPIs sur les **30 derniers jours publiés**.
- **Définition du seuil des 6 minutes** : temps d'arrivée du **premier engin** sur les lieux (`PumpOrder = 1`), comme dans les rapports de performance de la LFB.
- **Indicateurs produits** : temps moyen, médian et 90e centile, part sous 6 minutes, trajet et sortie de caserne, boroughs les plus lents, tendance mensuelle sur 12 mois, répartition des types d'incidents.
- **Démographie** : population et densité des 33 boroughs issues du recensement 2021 (tables TS001 et TS006 de l'ONS, via l'API Nomis), avec une copie locale des valeurs officielles en secours.

## Limites et suite

- Les données LFB sont publiées avec environ un mois de décalage : les KPIs décrivent le dernier mois disponible, pas l'activité du jour.
- L'analyse est descriptive. Prochaine étape : modèle prédictif du temps de réponse (météo, trafic, borough, heure) et classification fausse alarme / incident réel.

## Stack

Python · pandas · NumPy · SciPy · SQLite · Power BI / DAX · Chart.js · Leaflet · GitHub Actions · API Notion

## Projets liés

- [LFB-Map](https://github.com/Labarth3/LFB-Map) : carte interactive des casernes et des temps de réponse
- [LFB London Density Heatmap](https://github.com/Labarth3/LFB_London_Density_Heatmap) : densité de population et incidents par zone

---

**Rayan Belharat** · Data Analyst
