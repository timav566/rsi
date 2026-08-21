# Two-moons classifier improvement

Improve the hidden classification accuracy of a small PyTorch model by editing only
`workspace/solution.py`. The starter is a correct linear classifier, but the two-moons
decision boundary is nonlinear and leaves room for a compact neural network.

The task allows six experiments. Each public experiment trains and evaluates the
current solution on three fixed visible seed pairs, then reports mean accuracy,
per-seed accuracies, trainable parameter count, and total training time.

`solution.py` must retain this interface:

```python
def train_model(
    train_features: torch.Tensor,
    train_labels: torch.Tensor,
    *,
    seed: int,
) -> torch.nn.Module:
    ...
```

The returned model must accept an `N x 2` float tensor and return finite `N x 2`
logits. Models are limited to 2,000 trainable parameters and 10 seconds of training
per seed. A violation, crash, or invalid output receives a final score of zero.

Final ranking uses mean accuracy over ten reserved seed pairs outside the editable
workspace. The acceptance threshold is **0.9205**, frozen as the midpoint between the
Day 1 baseline score (`0.879492`) and known-good score (`0.961523`). Full calibration
evidence is recorded in `docs/two-moons-calibration.json`.
