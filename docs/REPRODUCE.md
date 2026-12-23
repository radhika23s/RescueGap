# Reproduction guide

Run all commands from the repository root. The historical map and API use the committed exports, so you can skip the machine learning setup for a demo.

## Inspect the API

With the server running, [Swagger UI](http://127.0.0.1:8000/docs) exposes the following routes.

| GET path | Response |
| --- | --- |
| `/health` | Health and number of examples |
| `/areas` | Area IDs, names, split membership and bounds |
| `/areas/2-18-60` | Complete saved GeoJSON, with predicted and reference rankings |
| `/areas/2-18-60/roads` | Segments, flood scores, decisions and reference flags |
| `/areas/2-18-60/isolation` | Building footprints, eligibility, attached road and access status |
| `/areas/2-18-60/priorities` | Single and paired restoration gains |
| `/areas/2-18-60/review` | Recomputed changes from flipping each road assumption individually |
| `/evaluation` | Pilot metrics for German validation and the original Louisiana group |
| `/evaluation/louisiana` | Original model only. Both Louisiana groups with road and building-only counts and scores |

Replace the example ID with any ID in `/areas`. The offline dashboard also bundles the additional closure lists from `examples/closures.json`. The API calculates road sensitivity when requested.

## Check the Louisiana comparison

In **Evaluation → Louisiana**, the first table uses `test.old` and `fresh.old` from [comparison.json](../examples/phase3/comparison.json). The detailed results below it use the original group in [results.json](../examples/results.json). The build checks that the original counts and F1 agree across both files. The candidate in the `new` entries stays out of the app.

Run this from the repository root to recalculate [both F1 comparisons](RESEARCH.md#which-method-had-higher-f1) without a data download.

```python
import json
from pathlib import Path

saved = json.loads(Path("examples/phase3/comparison.json").read_text())
for group in ("test", "fresh"):
    pilot = saved[group]["old"]
    for task in ("isolation", "flood_only"):
        counts = pilot["metrics"][task]
        tp, fp, fn = (counts[k] for k in ("tp", "fp", "fn"))
        score = 2 * tp / (2 * tp + fp + fn)
        assert round(score, 5) == counts["f1"]
        print(group, pilot["tiles"], task, f"{score:.1%}")
```

For a replay from images on both groups, follow [the Phase 3 scoring instructions](PHASE3.md#score-the-published-models) after installing and downloading the data there. The pilot-only commands below do not regenerate the second sample.

## Replay the trained model

The pilot ran on a CPU. The full image download and cached features together occupied about 2 GB. Allow additional space for packages, the encoder and temporary files. The source images and caches are excluded from Git. Use a fresh environment. The following commands use the PyTorch CPU package index on Linux.

```bash
python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements-ml.txt
python -m rescuegap.data
python -m rescuegap.prepare
python -m rescuegap.train --predict-only
python -m rescuegap.evaluate
python -m rescuegap.audit
```

The data step fetches the public CSV files and selected GeoTIFFs directly over HTTPS. No access key was required in this run. The preparation step downloads torchvision's ImageNet ResNet-34 weights and caches the frozen features under `work/cache`. The prediction step loads the committed decoder and computes outputs for all 83 validation and test scenes. The graph and audit steps overwrite the corresponding results in `examples/`. Use a separate checkout if you want to compare runs.

The committed decoder has SHA-256 digest `c842066a2abc7e1d0af533697d3280376060afac0239f88c4ce1dd4d9fe24cbf`. It requires the matching frozen encoder. The recorded run used Python 3.12, torch 2.16.0+cpu, torchvision 0.29.2+cpu, NumPy 2.3.5, Rasterio 1.5.2, Shapely 2.2.0, pyproj 3.8.0, affine 3.0.1 and NetworkX 3.7. Dependency ranges allow other compatible installations. Floating-point values can vary across environments.

### Train a new decoder

After data preparation, replace the prediction command with the training command below. Training also generates predictions and keeps the best validation checkpoint in `work/decoder.pt`. It does not replace the committed checkpoint.

```bash
python -m rescuegap.train --epochs 14
python -m rescuegap.evaluate
python -m rescuegap.audit
```

To reuse your own saved checkpoint, run `python -m rescuegap.train --predict-only --checkpoint work/decoder.pt`. Keep independent runs in different checkouts. Clear cached features when changing the underlying imagery, grid size or encoder.

### Refresh the interactive examples

The showcase step requires `gdalwarp` with WebP output support. The original run used GDAL 3.10.3. The selected scenes belong to the original sample. If you change the sample, update `CASES` in `rescuegap/showcase.py` as needed.

```bash
python -m rescuegap.showcase
python -m rescuegap.closures
npm ci --prefix web
npm run build --prefix web
npm test --prefix web
python -m pytest -q
cp web/dist/index.html demo/RescueGap.html
```

The standalone build appears in `web/dist/index.html`. The file in `demo/` is the archived presentation version. If you publish a new model, refresh that copy, the documented numbers, example-specific assertions and the walkthrough together.

## One-road sensitivity and optional facilities

Run the review without a server or ML installation after installing `requirements.txt`.

```bash
python -m rescuegap.review examples/2-18-60.geojson
python -m rescuegap.review examples/0-40-61.geojson --mode reference
```

The review reconstructs graph endpoints at the original pixel tolerance. Each row describes the assumed status, the affected building IDs and how many would change if only that assumption were reversed. A high count signals sensitivity, not the probability of an error.

For a separate hypothetical analysis, pass an independently reviewed GeoJSON FeatureCollection of WGS84 entrance points. Each feature must have `properties.amenity` equal to `hospital` or `shelter` and `properties.verified` set to boolean true. Verify each facility's location, availability at the time of the event and road connection before marking it. An entrance must lie in the tile and within 40 metres of a road node. This conservative filter may exclude valid entrances along long roads.

```bash
python -m rescuegap.review examples/0-40-61.geojson --facilities reviewed-entrances.geojson --facilities-only
```

Omit `--facilities-only` to retain boundary exits too. No verified facility file is bundled. This optional mode is tested with synthetic entrance coordinates and is excluded from the reported benchmark.

## Checks

Use Python 3.12 and Node.js 22. For the full suite on Linux, install the ML dependencies so pytest also runs the tests for masked loss, colour augmentation and German-only threshold selection. The checks use saved data and synthetic inputs. No training or imagery download is required.

```bash
python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements-ml.txt
npm ci --prefix web
npm run build --prefix web
npm test --prefix web
python -m pytest -q -rs
```

The web tests check the banner, both F1 comparisons and the opening example. The Python suite also covers road connectivity, paired repairs, the six exports, entrance validation, API responses, saved checkpoints and sample separation. GitHub Actions builds the explorer, runs the web tests and lightweight Python tests using `requirements.txt`, then builds the Docker image. The optional ML tests skip when their dependencies are missing.
