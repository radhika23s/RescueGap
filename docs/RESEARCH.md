# What changes when the model gets a road wrong?

The experiment compares two versions of the same road network. One removes road segments predicted to be flooded. The other removes segments annotated as flooded by SpaceNet. Differences between the two isolate the downstream effect of road classification errors under a fixed set of assumptions. Neither version establishes whether a specific vehicle could pass.

**“Cut off” means losing every road path to the tile edge.** Only buildings with a path before the flood count. The benchmark does not measure access to a hospital. On the Louisiana test, isolation recall was **21.8%**. The building-flood baseline scored higher on F1 than the road graph (38.1% versus 31.8%).

## Prior work and scope

| Work | Existing capability | Focus of this project |
| --- | --- | --- |
| [SpaceNet 8 challenge](https://spacenet.ai/sn8-challenge/) and [baseline and winning solutions](https://github.com/SpaceNetChallenge/SpaceNet8) | Flooded building and road mapping, with published paired-image segmentation methods | Hold geometry fixed and measure how flood-state errors propagate to buildings and road choices. |
| [Gangwal et al., critical facility accessibility and road criticality](https://udspace.udel.edu/items/12164e6d-f7f9-4b6d-82f9-39af4d0f7914) | Models partial road failure and prioritizes links that reconnect properties to facilities | Compare restoration choices based on predicted roads against outcomes in a label-based graph. |
| [Local floods induce large-scale abrupt failures of road networks](https://www.nature.com/articles/s41467-019-10063-w) | Studies how local disruptions can have network-wide consequences | Show building-level effects, including errors on roads assumed open. |
| [FloodMapp](https://www.floodmapp.com/faq-s) | Operational flood intelligence products for events before, during and after flooding | Provide a replayable historical experiment with explicit errors and downloadable scenarios. |

Road criticality, paired-image segmentation and scenario testing are established ideas. RescueGap's contribution here is an inspectable experiment linking the three. This focused search cannot establish a first-ever invention. The official challenge evaluates a broader task, so its leaderboard scores are not directly comparable.

## Method

1. Use the published image mapping and nonempty, labelled objects from the SpaceNet 8 reference CSVs. Retain tiles with at least four buildings and three road segments. Use the first post-event image. In Germany, columns below 37 train the model, column 37 is a buffer and higher columns validate it. Take the first 64 qualifying Louisiana-East IDs after sorting by their SHA-256 identifier hash. The sample rule ignores the flood outcomes.
2. Warp both RGB acquisitions to a common 256 × 256 grid covering the pre-event extent. Exclude zero-valued pixels from the loss. Rasterize marked buildings and buffer road lines by five original image pixels on either side. Evaluate pixel classification only on mapped infrastructure. Object geometry comes from the reference dataset.
3. Cache a frozen ImageNet-pretrained ResNet-34 feature pyramid for each acquisition. A small U-Net decoder concatenates matching feature levels, learns two flood outputs, and optimizes binary cross-entropy plus soft Dice loss. Spatial flips are applied to paired features and masks. The best validation loss occurred at epoch 7 of 14.
4. Average road scores along each segment and sample each building at an interior representative point. Select the object F1 threshold independently for each class on German validation data. Both selected 0.85. Scores have not been calibrated as probabilities.
5. Round road endpoints to 0.01 original pixel, preserving parallel segments in an undirected multigraph. Attach each building centroid to the nearest road within 60 metres, using local ellipsoidal distance scales. A destination is a road endpoint within one original pixel of a tile boundary. A building needs an open attached segment and a path to any destination. Exclude buildings without pre-event access from the isolation denominator.
6. Simulate reopening each predicted blocked road separately. The ranking sorts by the number of unique buildings reconnected, breaking ties by segment ID. Evaluate the top five simultaneously on the reference graph. Selecting an already open segment consumes a slot and adds no benefit. The longest-first and seeded random baselines share the same candidate set. Scores are summed across tiles. Multiple interventions never count the same building twice within a tile.
7. Test pairs separately. A pair appears only when it restores at least one building that neither road restores on its own. The explorer lists up to twelve such pairs, ranked by total gain. Closures flip open roads one at a time to reveal potential additional losses. Each experiment begins from its original network.

## What the numbers mean

On [tile 2-18-60](../examples/2-18-60.geojson), the model flagged 41 of 77 eligible buildings as isolated. It classified 16 of those 41 as dry. SpaceNet marks all 77 as flooded and the graph using the road labels isolates all 77. The 16 are building flood classification errors. The 36 missed access losses involve different buildings.

In the exported building properties, `predicted` and `reference` describe flooding. The graph computes `isolated` and `reference_isolated` from road conditions. Changing a building's flood flag alone cannot change a road path.

In Louisiana, 2,298 of 2,717 building records were eligible. Of the 664 reference-isolated records, **82 were annotated dry**. Only eight of the 664 had an attached road still open in the reference network. The other 656 lost access directly under the attached-road rule. This assumption dominates the outcome. A dry building can still be next to a flooded road.

| Louisiana isolation baseline | Precision | Recall | F1 |
| --- | ---: | ---: | ---: |
| Predict no losses | Undefined | 0% | 0% |
| Flag predicted flooded buildings | 51.0% | 30.4% | 38.1% |
| Check the attached road alone | 54.9% | 18.5% | 27.7% |
| Check road access to exits | 58.7% | 21.8% | 31.8% |

The graph improved on checking the attached road alone. The building-only proxy achieved a higher F1 than the graph, at lower precision. None of these measures is a comparison to field-confirmed isolation.

### One-road error audit

For each road where the model and annotation disagreed, replace that one road's prediction with its label. Hold every other road fixed. Count each building once if **any** such single correction fixes its estimated status. In Louisiana, this was possible for 588 of 621 disagreements. Different buildings can require different corrections. This retrospective diagnostic uses the labels and cannot tell a field team which road is actually wrong in a new event.

### Threshold sensitivity

These are exploratory reruns after observing the test outcome. The deployed pilot retains its validation-selected threshold. A fresh region would be needed for an unbiased estimate after retuning.

| Road threshold | Correctly flagged | False alarms | Misses | Isolation recall |
| ---: | ---: | ---: | ---: | ---: |
| 0.50 | 420 | 391 | 244 | 63.3% |
| 0.70 | 306 | 204 | 358 | 46.1% |
| **0.85** | **145** | **102** | **519** | **21.8%** |
| 0.95 | 63 | 28 | 601 | 9.5% |

[Machine-readable audit](../examples/audit.json) · [Implementation](../rescuegap/audit.py)

## Limits and next experiment

- Each tile ends at an artificial boundary. An exit may lead into another flooded area. Buildings and roads clipped at tile boundaries can appear in more than one tile. Counts refer to building records, never people or households.
- The nearest road can be across a wall, river or embankment. Treating an entire segment as blocked can exaggerate losses. The next experiment should compare entrances, alternate attachment points and a stitched network against verified closures.
- The predictor uses archived optical images and existing road geometry. It has no live feed, water depth, current, vehicle model or verified shelter availability. Imaging dates, regions, weather, alignment and local road types can affect transfer.
- Five reopenings per tile form a fixed comparison budget. Actual repair time, resource limits and feasibility could change a ranking. The paired analysis is quadratic in the number of blocked segments.
- Test the next model on a new event after calibration. A local deployment would need reviewed facility entrances, closure and reopening records, independent review and a suitable operational validation process.
