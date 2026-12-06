# Model evaluation

Trained at 2026-12-06 16:02 UTC.

### Demand forecast (test: hours from 2026-01-01)

Training hours: 2,520. Test hours: 1,032.

| Compared with | Hours | This project MAPE | Baseline MAPE | This project MAE (MW) | Baseline MAE (MW) |
|---|---:|---:|---:|---:|---:|
| Persistence (same hour 3 days earlier) | 1,032 | 7.5% | 8.5% | 1,443 | 1,691 |
| Seasonal naive (same hour 1 week earlier) | 576 | 6.5% | 6.4% | 1,290 | 1,313 |
| Eskom's own forecast | 720 | 6.6% | 3.9% | 1,302 | 784 |

### Load-shedding tomorrow (blocked cross-validation, one month held out at a time)

Labelled days with features: 135.

| Model | Days | Days with load-shedding | Accuracy | Precision | Recall | Brier |
|---|---:|---:|---:|---:|---:|---:|
| Logistic regression (this project) | 135 | 59 | 0.95 | 0.96 | 0.92 | 0.043 |
| Persistence (latest known day) | 135 | 59 | 0.96 | 0.97 | 0.95 | 0.037 |
