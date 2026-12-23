# Phase 3 experiment

Can a model trained on more German flood imagery detect more buildings that lose a road route to the map edge? Both versions use the same road graph. The reference is a simulation based on SpaceNet flood annotations. It does not establish real road closures or hospital access.

**The results are mixed.** On the previously unused Louisiana tiles, the new model found 10 more cut-off buildings but raised 24 more false alarms. F1 went from 40.6% to 41.3%. Total access errors increased from 457 to 471. It still missed 355 of 521 cut-off buildings. These results do not establish reliable rescue or navigation guidance.

The demo keeps the original pilot. German validation F1 for lost access dropped from 72.3% to 70.0%, with 34 more false alarms and only 3 more detections. We evaluated the new candidate as planned. Neither Louisiana group was used to choose the model, epoch or cutoffs.

## Two methods with the original model

The [app comparison](RESEARCH.md#which-method-had-higher-f1) holds the model fixed and changes the rule for predicting lost access. On the original 64 Louisiana tiles, building-only F1 was **38.1%** and road F1 was **31.8%**. On the previously unused 64 tiles, road F1 was **40.6%** and building-only F1 was **36.9%**. Both groups cover the same flood.

## Two models using the road method

The table counts buildings that lost their last road path to the tile edge. A missed case means the label-based simulation cut a building off and the model did not. A false alarm is the reverse. Each pair uses the same buildings and reference roads.

| Group | Model | Tiles | Eligible | Cut off | Detected | False alarms | Missed | Precision | Recall | F1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Germany · validation | old | 19 | 985 | 327 | 302 | 206 | 25 | 59.4% | 92.4% | 72.3% |
| Germany · validation | new | 19 | 985 | 327 | 305 | 240 | 22 | 56.0% | 93.3% | 70.0% |
| Louisiana · seen | old | 64 | 2298 | 664 | 145 | 102 | 519 | 58.7% | 21.8% | 31.8% |
| Louisiana · seen | new | 64 | 2298 | 664 | 166 | 90 | 498 | 64.8% | 25.0% | 36.1% |
| Louisiana · previously unused | old | 64 | 2316 | 521 | 156 | 92 | 365 | 62.9% | 29.9% | 40.6% |
| Louisiana · previously unused | new | 64 | 2316 | 521 | 166 | 116 | 355 | 58.9% | 31.9% | 41.3% |

### Other F1 scores

The building-only access baseline treats predicted building flooding as lost access. Its target is access loss. The other two tasks score the flood flags on individual roads and buildings.

| Group | Task | Old F1 | New F1 |
| --- | --- | ---: | ---: |
| Germany · validation | Building-only access baseline | 68.0% | 64.6% |
| Germany · validation | Road flooding | 72.0% | 71.2% |
| Germany · validation | Building flooding | 73.0% | 68.4% |
| Louisiana · seen | Building-only access baseline | 38.1% | 30.4% |
| Louisiana · seen | Road flooding | 40.9% | 46.6% |
| Louisiana · seen | Building flooding | 36.7% | 33.2% |
| Louisiana · previously unused | Building-only access baseline | 36.9% | 38.1% |
| Louisiana · previously unused | Road flooding | 31.5% | 42.5% |
| Louisiana · previously unused | Building flooding | 37.3% | 40.7% |

### Decisions frozen before Louisiana scoring

The lowest German validation loss was 1.07807 at epoch 1.

| Flood score cutoff | Old | New |
| --- | ---: | ---: |
| Roads | 0.85 | 0.45 |
| Buildings | 0.85 | 0.20 |

[Epochs and frozen thresholds](../examples/phase3/selection.json) · [Machine-readable results and per-tile counts](../examples/phase3/comparison.json) · [Data checks](../examples/phase3/coverage.json)

The [pre-test record](https://github.com/radhika23s/RescueGap/commit/ba8e4d69d2ae70285829654da5b4f7dddf180cf5) contains both threshold sets and the trained weight checksum. We compared the original model’s replay to its saved prediction arrays. All 19 German validation arrays and 64 original Louisiana arrays matched exactly.

## What changes

| | Original pilot | Phase 3 candidate |
| --- | --- | --- |
| Starting point | ImageNet ResNet-34 and a new decoder | Same ImageNet encoder and the trained pilot decoder |
| Training images | 65 German pairs | 145 German pairs, 144 with usable supervision |
| Trainable layers | Decoder | Decoder and the last residual block of ResNet-34 |
| Augmentation | Spatial flips of cached features | Spatial flips of aligned images and targets, plus colour changes on each image |
| Validation | 19 German pairs | The same 19 pairs |

The new run changes several things at once. The comparison measures their combined effect. It cannot tell us how much each change contributed.

### Training data

- We retain the [pilot split](../examples/manifest.json). German columns below 37 are for training. Column 37 is a buffer. Columns above 37 are for validation.
- The [extended manifest](../examples/phase3/manifest.json) adds every remaining mapped German training pair with labelled roads or buildings. Of the 80 additional pairs, 50 have only roads, 5 have only buildings and 25 have both. This is useful for pixel training even when there are too few buildings for an access test.
- One added tile, `10500500C4DD7000_0_25_62`, has no labelled pixels inside the valid area shared by both images. It stays in its batch and can affect decoder batch statistics, but contributes no labelled pixels to the loss. Missing labels are masked out.
- The road and building masks, image alignment, loss, graph rules and validation tiles stay fixed. Only the new training images receive random colour changes. Brightness and contrast vary by up to 22%, saturation by 25% and individual channel gain by 8%. We preserve the black no-data background.

### How selection works

1. Start from the published [pilot decoder](../checkpoints/resnet34-decoder.pt). Train the decoder and the last residual block (`layer4[-1]`, including both convolutions). Keep the earlier encoder layers and encoder batch-normalization running statistics frozen.
2. Use AdamW for 8 epochs, with batches of 5 and seed 31. Learning rates are 0.00003 for the block and 0.0005 for the decoder. These settings are fixed for this experiment.
3. Save the earliest epoch with the lowest German validation loss (masked binary cross-entropy plus Dice loss). For each model, select road and building thresholds separately on German validation using the pilot's object F1 search from 0.05 through 0.95 in steps of 0.05. The lower threshold wins a tie. No Louisiana outcome enters these choices.
4. Write the epoch history, thresholds and checksums before test scoring. The evaluation command checks the frozen inputs, runs both versions on exactly the same tiles and verifies that the old model reproduces the pilot's object and access scores.

### How to interpret the test

The original 64 Louisiana-East tiles have already been seen. The second group uses the next 64 previously unused qualifying IDs in the pilot’s SHA-256 ordering. Selection requires a mapped image pair, at least 4 buildings and at least 3 roads. It never ranks tiles by flooding, model confidence or access outcomes. The groups share no before or after image IDs.

Both groups cover **the same region and the same flood**. The [image check](../examples/phase3/coverage.json) found 584 distinct file checksums. In the pre-flood images, 39 of the 64 new tile bounds come within one original pixel of earlier test bounds, including diagonal neighbours. No pair overlapped by more than a pixel in both directions. No German training tile was that close to a German validation tile. This checks performance on previously unused tiles. Testing transfer to another region would require a different event. Once scored, these tiles also count as seen. Keep the results out of future tuning.

## Reproduce the comparison

You can score the saved weights or train a new candidate. Each route uses a fresh checkout so it cannot overwrite another experiment. The app continues to display the original pilot.

### Install and download

Use a fresh checkout with Python 3.12. Run from the repository root. The first step needs internet access to download SpaceNet data. PyTorch downloads the ImageNet weights on first use. The experiment runs on CPU.

```bash
python -m pip install torch==2.16.0 torchvision==0.29.2 --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements-ml.txt
python -m rescuegap.phase3_data
```

### Score the published models

```bash
python -m rescuegap.phase3_restore
python -m rescuegap.phase3_score
```

The file transfer limit required splitting the trained weights into [part 1](../checkpoints/phase3.pt.001) and [part 2](../checkpoints/phase3.pt.002). The [restore command](../rescuegap/phase3_restore.py) joins them in order, checks the SHA-256 digest against the selection record and writes `work/phase3/tuned.pt`. It also restores the selected cutoffs. No training is required.

### Train from the original pilot

Use these commands after the data download in a separate checkout.

```bash
python -m rescuegap.phase3
python -m rescuegap.phase3_audit
python -m rescuegap.phase3_score
```

The data command resumes missing files. The training command refuses to replace an existing selection. The scoring command checks that the manifest and checkpoints still match that selection. Predictions, training output and comparisons live under `work/phase3/`. The commands leave the pilot app, pilot checkpoint and prior predictions intact.

[Data split](../rescuegap/phase3_data.py) · [Training and selection](../rescuegap/phase3.py) · [Paired scoring](../rescuegap/phase3_score.py)
