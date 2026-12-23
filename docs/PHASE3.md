# Phase 3 experiment

Can a model trained on more German flood imagery detect more buildings that lose a road route to the map edge? Both versions use the same road graph. The reference is a simulation based on SpaceNet flood annotations. It does not establish real road closures or hospital access.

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

## Run the experiment

Use a fresh checkout with Python 3.12. Run from the repository root. The first step needs internet access to download SpaceNet data. PyTorch downloads the ImageNet weights on first use. The experiment runs on CPU.

```bash
python -m pip install torch==2.16.0 torchvision==0.29.2 --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements-ml.txt
python -m rescuegap.phase3_data
python -m rescuegap.phase3
python -m rescuegap.phase3_audit
python -m rescuegap.phase3_score
```

The data command resumes missing files. The training command refuses to replace an existing selection. The scoring command checks that the manifest and checkpoints still match that selection. Predictions, training output and comparisons live under `work/phase3/`. The commands leave the pilot app, pilot checkpoint and prior predictions intact.

[Data split](../rescuegap/phase3_data.py) · [Training and selection](../rescuegap/phase3.py) · [Paired scoring](../rescuegap/phase3_score.py)
