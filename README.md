# RescueGap

[![Build and tests](https://github.com/radhika23s/RescueGap/actions/workflows/checks.yml/badge.svg)](https://github.com/radhika23s/RescueGap/actions/workflows/checks.yml)

RescueGap compares satellite images before and after a flood, then simulates what happens when flooded roads close. **“Cut off” means a building had a road path to the tile edge before the flood and has none left in the simulation.** The benchmark does not check routes to hospitals or travel beyond the image.

**The original pilot’s Louisiana test recall was 21.8%.** The road graph detected 145 of the 664 buildings cut off in the simulation based on SpaceNet road labels. A simple baseline that flags every predicted flooded building as cut off scored **higher F1 (38.1%)** than the road graph **(31.8%)**.

[Phase 3 comparison and trained weights](docs/PHASE3.md) · The demo still uses the original pilot. On 64 previously unused tiles from the same Louisiana flood, fine-tuning raised access F1 from 40.6% to 41.3% but added 24 false alarms. German validation F1 fell from 72.3% to 70.0%.

[Download the offline explorer](https://github.com/radhika23s/RescueGap/raw/refs/heads/main/demo/RescueGap.html) · [Watch the two-minute walkthrough](https://github.com/radhika23s/RescueGap/raw/refs/heads/main/demo/RescueGap_Walkthrough.mp4) · [Results and limitations](docs/RESEARCH.md) · [Run the pipeline](docs/REPRODUCE.md)

[![Model error on tile 2-18-60. The 16 highlighted buildings were predicted dry and isolated, but SpaceNet marks all 16 as flooded.](demo/access.jpg)](demo/RescueGap_Walkthrough.mp4)

*Historical research prototype. All road closures and access outcomes are simulated. Do not use it for navigation, dispatch or safety decisions. Adapted imagery and labels from SpaceNet 8, SpaceNet Partners, Maxar and OpenStreetMap contributors. [CC BY-SA 4.0 and attribution](examples/ATTRIBUTION.md).*

## Try it in two minutes

Download [RescueGap.html](demo/RescueGap.html) using GitHub’s **Download raw file** button. Open the saved file in a browser. All six examples are embedded, so the map works offline without a GPU or API key.

1. **Spot a model error.** On Louisiana tile `2-18-60`, switch from **AI estimate** to **Human-marked answer**. Of the 77 buildings with pre-flood access, the model flags 41 as cut off and calls 16 of those dry. SpaceNet marks all 77 as flooded (0 dry), and the road labels put all 77 in the cut-off group. For those 16, the model got the access loss right and the flood status wrong. It also missed 36 other access losses. Switch back to **AI estimate** for the next step.
2. **Challenge an assumption.** Choose **Closures** and select `R025`. If this road is actually blocked, another 13 buildings lose access in the model. The scenario is hypothetical.
3. **Try a joint intervention.** On German tile `0-40-61`, reopening `R057` reconnects three buildings in the simulation. Under **Road pairs**, reopening `R056` and `R057` together reconnects nine. Six of them require both roads.
4. **See a failure.** On Louisiana tile `2-16-49`, switch from **AI estimate** to **Human-marked answer**. The count rises from zero to 147. Open **Evaluation** to see results across all 64 test tiles.

The imagery controls change the photograph. **AI estimate** uses predicted flooding. **Human-marked answer** uses the flooding people marked in SpaceNet. In both views, the app simulates road access. **How it works** explains the steps. **Export GeoJSON** downloads both sets of results and the scenario lists for the active tile. Building and road IDs are local to each tile.

## What the test showed

We trained on 65 German tiles, selected the checkpoint and thresholds on 19 geographically separate German tiles, then evaluated on 64 Louisiana tiles. These are our own splits of the publicly labelled SpaceNet 8 training areas. The six interactive scenes were selected for illustration after evaluation.

| Isolation metric | Germany validation | Louisiana test |
| --- | ---: | ---: |
| Eligible buildings | 985 | 2,298 |
| Isolated according to reference | 327 | 664 |
| Correctly identified | 302 | 145 |
| False alarms | 206 | 102 |
| Missed | 25 | 519 |
| Precision | 59.4% | 58.7% |
| Recall | 92.4% | 21.8% |
| F1 | 72.3% | 31.8% |
| Access status differs | 23.5% | 27.0% |

**The strongest limitation is poor transfer between regions.** On the Louisiana test, 621 building access estimates differed from the label-based simulation. The graph caught 145 of 664 isolated buildings. A simple baseline that used predicted building flooding as a proxy for lost access actually scored higher on F1 in Louisiana (38.1%).

**Road prioritization is a separate question.** Across the Louisiana test, simulating up to five reopenings per tile restored access to 35 unique building records when candidates were ranked by predicted gain, compared with 18 for longest first and 16.95 on average for random selection. All three methods received the same predicted candidate roads.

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
python -m pytest -q
python -m uvicorn rescuegap.api:app --port 8000
```

Open [the map](http://127.0.0.1:8000) or [the API documentation](http://127.0.0.1:8000/docs). The server loads the web build at startup.

For Docker, run the following from the repository root.

```bash
docker build -t rescuegap .
docker run --rm -p 127.0.0.1:8000:8000 rescuegap
```

For model inference, training, destination analysis and API examples, see [the reproduction guide](docs/REPRODUCE.md). The [research notes](docs/RESEARCH.md) compare prior work, explain the checks and list the assumptions that need field validation.
