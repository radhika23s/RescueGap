# RescueGap

[![Build and tests](https://github.com/radhika23s/RescueGap/actions/workflows/checks.yml/badge.svg)](https://github.com/radhika23s/RescueGap/actions/workflows/checks.yml)

RescueGap compares satellite images before and after a flood, then simulates what happens when flooded roads close. **“Cut off” means a building had a road path to the tile edge before the flood and has none left in the simulation.** The benchmark does not check routes to hospitals or travel beyond the image.

**The app uses the original model. On the original 64 Louisiana tiles, its road method had 21.8% recall.** It found 145 of 664 buildings cut off in the simulation based on SpaceNet road labels. The simpler method, which treats every building predicted to be flooded as cut off, had higher F1 on that group. **The road method had higher F1 on the previously unused tiles.**

| Louisiana sample · original model | Road F1 | Building-only F1 | Road recall |
| --- | ---: | ---: | ---: |
| Original 64 tiles | 31.8% | **38.1%** | 21.8% |
| Previously unused 64 tiles | **40.6%** | 36.9% | 29.9% |

Both groups come from the same region and flood. [The saved counts](examples/phase3/comparison.json) show why the ranking changed. On the second group the simpler method identified 21 more genuine cases in the simulation, but raised 170 more false alarms. F1 balances precision and recall.

[Separate Phase 3 experiment](docs/PHASE3.md) · With the road method, the fine-tuned candidate scored 41.3% F1 on the second group and added 24 false alarms compared with the original model. German validation F1 fell from 72.3% to 70.0%.

[Download the offline explorer](https://github.com/radhika23s/RescueGap/raw/refs/heads/main/demo/RescueGap.html) · [Watch the two-minute walkthrough](https://github.com/radhika23s/RescueGap/raw/refs/heads/main/demo/RescueGap_Walkthrough.mp4) · [Results and limitations](docs/RESEARCH.md) · [Run the pipeline](docs/REPRODUCE.md)

[10 interview questions with simple Hinglish answers](docs/INTERVIEW.md)

[![Model error on tile 2-18-60. The 16 highlighted buildings were predicted dry and isolated, but SpaceNet marks all 16 as flooded.](demo/access.jpg)](demo/RescueGap_Walkthrough.mp4)

*Historical research prototype. All road closures and access outcomes are simulated. Do not use it for navigation, dispatch or safety decisions. Adapted imagery and labels from SpaceNet 8, SpaceNet Partners, Maxar and OpenStreetMap contributors. [CC BY-SA 4.0 and attribution](examples/ATTRIBUTION.md).*

## Try it in two minutes

Download [RescueGap.html](demo/RescueGap.html) using GitHub’s **Download raw file** button. Open the saved file in a browser. All six examples are embedded, so the map works offline without a GPU or API key.

1. **Spot a model error.** On Louisiana tile `2-18-60`, switch from **AI estimate** to **Human-marked answer**. Of the 77 buildings with pre-flood access, the model flags 41 as cut off and calls 16 of those dry. SpaceNet marks all 77 as flooded (0 dry), and the road labels put all 77 in the cut-off group. For those 16, the model got the access loss right and the flood status wrong. It also missed 36 other access losses. Switch back to **AI estimate** for the next step.
2. **Challenge an assumption.** Choose **Closures** and select `R025`. If this road is actually blocked, another 13 buildings lose access in the model. The scenario is hypothetical.
3. **Try a joint intervention.** On German tile `0-40-61`, reopening `R057` reconnects three buildings in the simulation. Under **Road pairs**, reopening `R056` and `R057` together reconnects nine. Six of them require both roads.
4. **See a failure.** On Louisiana tile `2-16-49`, switch from **AI estimate** to **Human-marked answer**. The count rises from zero to 147. Open **Evaluation** to compare both Louisiana groups, then scroll down for details on the original group.

The imagery controls change the photograph. **AI estimate** uses predicted flooding. **Human-marked answer** uses the flooding people marked in SpaceNet. In both views, the app simulates road access. **How it works** explains the steps. **Export GeoJSON** downloads both sets of results and the scenario lists for the active tile. Building and road IDs are local to each tile.

## What the test showed

We trained on 65 German tiles, selected the checkpoint and thresholds on 19 geographically separate German tiles, then evaluated on 64 Louisiana tiles. We later replayed the same model on another 64 previously unused Louisiana tiles. These are our own splits of the publicly labelled SpaceNet 8 training areas. The six interactive scenes were selected for illustration after evaluation.

| Original model · road method | Germany validation | Louisiana original 64 | Louisiana previously unused 64 |
| --- | ---: | ---: | ---: |
| Eligible buildings | 985 | 2,298 | 2,316 |
| Isolated according to reference | 327 | 664 | 521 |
| Correctly identified | 302 | 145 | 156 |
| False alarms | 206 | 102 | 92 |
| Missed | 25 | 519 | 365 |
| Precision | 59.4% | 58.7% | 62.9% |
| Recall | 92.4% | 21.8% | 29.9% |
| F1 | 72.3% | 31.8% | 40.6% |
| Access status differs | 23.5% | 27.0% | 19.7% |

**Transfer between regions remains a limitation.** The road method missed most reference access losses in both Louisiana groups. Both groups have now been evaluated. A test on a different flood would tell us more about transfer.

**Road prioritization is a separate question.** Across the original 64 Louisiana tiles, simulating up to five reopenings per tile restored access to 35 unique building records when candidates were ranked by predicted gain, compared with 18 for longest first and 16.95 on average for random selection. All three methods received the same predicted candidate roads.

[Full results](examples/results.json) · [Threshold and individual error audit](examples/audit.json) · [Training history](examples/history.json) · [Image manifest](examples/manifest.json)

## How it works

```mermaid
flowchart TD
  I["Aligned image pairs"] --> E["Shared ResNet-34 encoder"]
  E --> U["U-Net decoder"]
  U --> S["Road and building flood scores"]
  S --> P["Predicted road states"]
  L["SpaceNet flood labels"] --> R["Reference road states"]
  G["Mapped roads, buildings and exits"] --> A["Access simulation"]
  P --> A
  R --> A
  A --> D["Compare building access"]
  A --> C["Test closures and reopenings"]
  C --> V["GeoJSON and map"]
  D --> V
```

The **React and Leaflet explorer** reads precomputed results. A **FastAPI** service exposes the same data to other clients. The **PyTorch** model and **NetworkX** simulations run offline. The optional review tool accepts manually verified hospital and shelter entrances. The published benchmark uses tile exits only.

## Run locally

Use Python 3.12 and Node.js 22 or newer from the repository root.

```bash
python -m pip install -r requirements.txt
npm ci --prefix web
npm run build --prefix web
npm test --prefix web
python -m pytest -q
python -m uvicorn rescuegap.api:app --port 8000
```

Open [the map](http://127.0.0.1:8000) or [the API documentation](http://127.0.0.1:8000/docs). The server loads the web build at startup.

For Docker, run the following from the repository root.

```bash
docker build -t rescuegap .
docker run --rm -p 127.0.0.1:8000:8000 rescuegap
```

For the [full test suite including ML](docs/REPRODUCE.md#checks), inference, training, destination analysis and API examples, see [the reproduction guide](docs/REPRODUCE.md). The [research notes](docs/RESEARCH.md) compare prior work, explain the checks and list the assumptions that need field validation.
