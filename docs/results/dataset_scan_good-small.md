| System | Field F1 (95% CI) | Difference to Agent C (95% CI) | Perfect documents | Invented values | Calls/doc | Seconds/doc |
|---|---|---|---|---|---|---|
| Agent A | 0.897 (0.856 to 0.930) | -0.042 (-0.075 to -0.008) | 11/30 | 6/21 | 1.0 | 1.2 |
| Agent B | 0.919 (0.880 to 0.953) | -0.020 (-0.052 to +0.012) | 15/30 | 4/21 | 1.0 | 1.1 |
| Agent C | 0.938 (0.906 to 0.967) | baseline | 17/30 | 0/21 | 1.0 | 1.3 |
| majority | 0.939 (0.898 to 0.972) | +0.000 (-0.028 to +0.028) | 19/30 | 3/21 | 3.0 | 3.6 |
| judge | 0.917 (0.870 to 0.956) | -0.022 (-0.055 to +0.010) | 16/30 | 6/21 | 3.8 | 3.8 |
| weighted | 0.939 (0.907 to 0.968) | +0.001 (-0.024 to +0.025) | 16/30 | 5/21 | 3.8 | 3.8 |
| oracle | 0.966 (0.937 to 0.989) | +0.028 (+0.006 to +0.052) | 23/30 | 0/21 | - | - |

What F1 hides:

| System | Precision | Recall | Accuracy | Invention rate | Seconds p50 / p95 | Tokens/doc | Fallbacks |
|---|---|---|---|---|---|---|---|
| Agent A | 0.890 | 0.903 | 0.890 | 29% | 1.1 / 1.3 | 1023 | 0 |
| Agent B | 0.915 | 0.922 | 0.914 | 19% | 0.6 / 0.7 | 1037 | 0 |
| Agent C | 0.972 | 0.907 | 0.914 | 0% | 1.1 / 1.5 | 1005 | 0 |
| majority | 0.937 | 0.941 | 0.934 | 14% | 2.7 / 3.4 | 3065 | 0 |
| judge | 0.912 | 0.922 | 0.907 | 29% | 3.1 / 3.8 | 3693 | 0 |
| weighted | 0.934 | 0.944 | 0.931 | 24% | 3.0 / 3.9 | 3765 | 0 |

Confidence and verifier:

| Strategy | Brier score | Calibration error | Wrong fields |
|---|---|---|---|
| majority | 0.041 | 0.026 | 19 |
| judge | 0.039 | 0.033 | 27 |
| weighted | 0.052 | 0.035 | 20 |

The verifier model judged 80 claims and was right about 46. It accepted 32 of the 47 false ones.

Field F1 by difficulty:

| System | easy (6) | inconsistent_total (1) | long (5) | look_alikes (24) | missing_fields (7) | scan_noise (6) |
|---|---|---|---|---|---|---|
| Agent A | 0.966 | 1.000 | 0.792 | 0.878 | 0.857 | 0.835 |
| Agent B | 0.991 | 1.000 | 0.896 | 0.899 | 0.896 | 0.835 |
| Agent C | 1.000 | 1.000 | 0.897 | 0.921 | 0.957 | 0.860 |
| majority | 1.000 | 1.000 | 0.896 | 0.922 | 0.926 | 0.835 |
| judge | 1.000 | 1.000 | 0.863 | 0.894 | 0.878 | 0.832 |
| weighted | 1.000 | 1.000 | 0.917 | 0.922 | 0.907 | 0.877 |
| oracle | 1.000 | 1.000 | 0.936 | 0.957 | 0.978 | 0.887 |
