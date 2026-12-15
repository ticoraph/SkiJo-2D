# SkiJo 2D

[Version française](README.md)

Skījō (スキー場) means “ski resort” in Japanese.

This public R&D project turns piste maps into structured data: pistes, ski lifts, legends, activities and other visible information.

The project is self-contained for reproducing published results. It contains a public map inventory, reference lifts and cleaned, structured extractions. It requires no database, other local repository or paid API call to regenerate the CSV files in `data/outputs/`.

## Published data

`data/imported/` contains:

- `slope_map_inventory.csv`: map metadata, source URL and SHA-256;
- `database_lifts.csv`: public lifts used for comparison;
- `extraction_records.jsonl`: publishable structured extractions, without raw OCR, internal identifiers, local paths or billing information.

Map images are not redistributed. A publicly accessible image generally remains protected by copyright. URLs are kept for traceability and to allow optional downloads in accordance with each source's terms.

The repository's MIT license covers the project code. It grants no rights to third-party maps, trademarks, names or other content; those rights remain with their respective holders.

## Installation

The project uses Python 3.11 or 3.12. From the repository root:

```bash
python -m venv .venv
./.venv/bin/python -m pip install -e ".[notebook]"
```

Tesseract is optional and used only for new extraction experiments. On macOS:

```bash
brew install tesseract
```

## Reproduce results

This command runs the notebook without network or OpenAI calls:

```bash
./.venv/bin/python scripts/run_analysis.py
```

It reads `data/imported/extraction_records.jsonl` and regenerates the files in `data/outputs/`.

The notebook can also be opened in JupyterLab:

```bash
./.venv/bin/jupyter lab
```

## Download maps for a new experiment

Downloading is optional. Before using it, check the terms and licenses of the source sites. Files are written to `data/maps/`, ignored by Git, then checked using their SHA-256:

```bash
./.venv/bin/python scripts/download_maps.py --accept-source-terms --limit 3
```

Some URLs may have expired or return a different version. The script reports an error or `hash_mismatch` rather than silently accepting the file.

## New vision extraction

A new extraction requires an API key and may incur costs:

```bash
cp .env.example .env
```

In the notebook, keep `LIMIT = 3` initially, then explicitly set `RUN_EXTRACTION = True`. Raw responses, OCR text and caches remain in `data/cache/` and `data/working/`, both ignored by Git.

## Future image hosting

If rights holders authorize redistribution, a Hugging Face dataset is suitable for these images and their metadata. A JPEG version limited to 2,048 pixels at quality 82 is approximately 344 MiB for the current inventory, versus approximately 1.22 GiB for the originals. Kaggle could serve as an analytical mirror, but is not required to run this project.

## Web showcase (Vercel)

Static site: a list of resorts and, for each plan, the original image (linked by URL, never copied),
the model confidence, the slopes and lifts read, and the comparison with `database_lifts.csv`.
No model runs online: everything is precomputed from `data/imported/` and `data/outputs/`.

```bash
./.venv/bin/python scripts/build_site.py      # builds dist/ (git-ignored, ~3 MB)
npx vercel deploy dist --prod                 # standalone Vercel project, not linked to Git
```

The "confidence" is the model's own uncalibrated estimate. E-mail addresses read on the plans are stripped from the site.

## Python package

Reusable code lives in `src/resort_slope_maps/`. Applications using it in production should pin an immutable Git revision. A laboratory change is promoted only after explicit validation.

Resort-size classification and 3D are in other repositories.

## Data and rights

The MIT license covers the code. It grants no rights to piste maps, trademarks or resort names, which remain with their holders: maps are not redistributed, only their URLs and SHA-256 fingerprints are. Operator contact addresses appearing on some public maps are present in a few extraction rows; to request removal, use the [Discussions](https://github.com/ticoraph/ticoraph/discussions) of the profile repository.

## Contributing

This repository is not open to contributions. For discussion, use the [Discussions](https://github.com/ticoraph/ticoraph/discussions) of the profile repository.

## License

[MIT](LICENSE)
