| System | Field F1 (95% CI) | Difference to Agent A (95% CI) | Perfect documents | Invented values | Calls/doc | Seconds/doc |
|---|---|---|---|---|---|---|
| Agent A | 0.979 (0.961 to 0.994) | baseline | 25/30 | 0/21 | 1.0 | 2.8 |
| Agent B | 0.970 (0.941 to 0.992) | -0.009 (-0.023 to +0.000) | 24/30 | 0/21 | 1.0 | 1.3 |
| Agent C | 0.912 (0.854 to 0.957) | -0.067 (-0.124 to -0.027) | 16/30 | 1/21 | 1.0 | 4.8 |
| majority | 0.979 (0.961 to 0.994) | +0.000 (+0.000 to +0.000) | 25/30 | 0/21 | 3.0 | 8.9 |
| judge | 0.972 (0.945 to 0.993) | -0.007 (-0.020 to +0.000) | 24/30 | 1/21 | 3.5 | 11.3 |
| weighted | 0.978 (0.960 to 0.992) | -0.002 (-0.009 to +0.004) | 23/30 | 1/21 | 3.5 | 10.2 |
| oracle | 0.979 (0.961 to 0.994) | +0.000 (+0.000 to +0.000) | 25/30 | 0/21 | - | - |

What F1 hides:

| System | Precision | Recall | Accuracy | Invention rate | Seconds p50 / p95 | Tokens/doc | Fallbacks |
|---|---|---|---|---|---|---|---|
| Agent A | 0.985 | 0.974 | 0.976 | 0% | 2.4 / 3.0 | 1020 | 0 |
| Agent B | 0.970 | 0.970 | 0.972 | 0% | 0.8 / 1.0 | 1036 | 0 |
| Agent C | 0.983 | 0.851 | 0.859 | 5% | 4.8 / 5.9 | 1253 | 0 |
| majority | 0.985 | 0.974 | 0.976 | 0% | 8.0 / 10.3 | 3309 | 0 |
| judge | 0.970 | 0.974 | 0.972 | 5% | 9.1 / 36.8 | 3706 | 0 |
| weighted | 0.985 | 0.970 | 0.969 | 5% | 9.4 / 13.9 | 3736 | 1 |

Confidence and verifier:

| Strategy | Brier score | Calibration error | Wrong fields |
|---|---|---|---|
| majority | 0.026 | 0.038 | 7 |
| judge | 0.023 | 0.048 | 8 |
| weighted | 0.038 | 0.051 | 9 |

The verifier model judged 43 claims and was right about 39. It accepted 1 of the 10 false ones.

Field F1 by difficulty:

| System | easy (6) | inconsistent_total (1) | long (5) | look_alikes (24) | missing_fields (7) | scan_noise (6) |
|---|---|---|---|---|---|---|
| Agent A | 1.000 | 1.000 | 0.967 | 0.974 | 0.978 | 0.920 |
| Agent B | 1.000 | 1.000 | 0.915 | 0.962 | 0.978 | 0.897 |
| Agent C | 0.991 | 1.000 | 0.800 | 0.889 | 0.945 | 0.865 |
| majority | 1.000 | 1.000 | 0.967 | 0.974 | 0.978 | 0.920 |
| judge | 1.000 | 1.000 | 0.936 | 0.965 | 0.968 | 0.897 |
| weighted | 1.000 | 1.000 | 0.967 | 0.971 | 0.968 | 0.929 |
| oracle | 1.000 | 1.000 | 0.967 | 0.974 | 0.978 | 0.920 |
