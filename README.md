# SkiJo 2D

Skījō (スキー場) signifie « station de ski » en japonais.

Extraction des plans de pistes de ski 2D, en Python et notebooks Jupyter. Les données d'entrée et les résultats sont versionnés : tout se reproduit sans base de données, sans clé API et sans autre dépôt.

La classification de la taille des stations et la 3D sont désormais dans d'autres dépôts.

## Projet

| Projet | Ce qu'il fait | Résultats |
| --- | --- | --- |
| [`resort_slope_maps`](resort_slope_maps/) | Transforme des plans de pistes en données structurées (pistes, remontées, légendes, activités) avec un LLM de vision, puis compare les remontées lues aux remontées d'une base de référence. | `data/outputs/*.csv` |

## Démarrage rapide

Python 3.11 ou 3.12.

```bash
# Extraction depuis les plans de pistes (~12 s, sans appel réseau ni clé)
cd resort_slope_maps
python -m venv .venv
./.venv/bin/python -m pip install -e ".[notebook]"
./.venv/bin/python scripts/run_analysis.py
```

Les notebooks s'ouvrent aussi dans JupyterLab. Le détail du projet est dans son `README.md`.

## Données et droits

La licence MIT couvre le code. Elle ne donne aucun droit sur les plans de pistes, les marques ni les noms de stations, qui restent à leurs titulaires : les plans ne sont pas redistribués, seuls leur URL et leur empreinte SHA-256 le sont. Les adresses de contact d'exploitants qui figurent sur certains plans publics apparaissent dans quelques lignes des extractions ; pour en demander le retrait, passez par les [Discussions](https://github.com/ticoraph/ticoraph/discussions).

## Contribuer

Ce dépôt n'est pas ouvert aux contributions. Pour échanger, utilisez les [Discussions](https://github.com/ticoraph/ticoraph/discussions) du dépôt de profil.

## Licence

[MIT](LICENSE)
