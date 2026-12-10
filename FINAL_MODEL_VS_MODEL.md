# Final Model-vs-Model Design

## Model-vs-Model is checkpoint-only

Upload one `.pth`/`.pt` checkpoint per model. JSON, LOG and dataset uploads are not required for this pipeline.

The first uploaded model is the **Reference / Best Model**. Any number of additional models can be added and compared pairwise.

## Report

1. Model Summary
2. Model-vs-Model Consistency
3. Pairwise Checkpoint Comparison
4. Checkpoint Parameters
5. Interpretation

### Detection metrics

Release, Pitching, Impact, frame difference and missing events are **not derivable from a `.pth` file alone**. The report explicitly marks these as `Not available` rather than inventing values. Those metrics require inference outputs from every model on the same dataset.

### Checkpoint metrics

The report compares:

- Total parameters
- Trainable parameters when present in the checkpoint
- Non-trainable parameters when present
- Tensor count
- Checkpoint size
- Epoch / input size / number of classes when available
- Pairwise parameter difference
- Shared tensors
- Shape-compatible tensors
- Structural consistency based on tensor names/shapes

The PDF is intentionally concise; Excel contains the structured comparison tables.
