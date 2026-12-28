| System | Field F1 (95% CI) | Difference to Agent A (95% CI) | Perfect documents | Invented values | Calls/doc | Seconds/doc |
|---|---|---|---|---|---|---|
| Agent A | 0.923 (0.897 to 0.949) | baseline | 12/30 | 1/21 | 1.0 | 2.8 |
| Agent B | 0.914 (0.883 to 0.945) | -0.009 (-0.024 to +0.006) | 12/30 | 1/21 | 1.0 | 1.4 |
| Agent C | 0.882 (0.835 to 0.925) | -0.041 (-0.082 to -0.011) | 10/30 | 0/21 | 1.0 | 4.9 |
| majority | 0.925 (0.899 to 0.951) | +0.002 (+0.000 to +0.006) | 13/30 | 0/21 | 3.0 | 9.1 |
| judge | 0.927 (0.901 to 0.953) | +0.004 (+0.000 to +0.009) | 13/30 | 0/21 | 3.5 | 10.3 |
| weighted | 0.921 (0.894 to 0.949) | -0.002 (-0.009 to +0.004) | 13/30 | 0/21 | 3.6 | 11.0 |
| oracle | 0.931 (0.907 to 0.954) | +0.008 (+0.000 to +0.018) | 13/30 | 0/21 | - | - |

What F1 hides:

| System | Precision | Recall | Accuracy | Invention rate | Seconds p50 / p95 | Tokens/doc | Fallbacks |
|---|---|---|---|---|---|---|---|
| Agent A | 0.932 | 0.914 | 0.917 | 5% | 2.5 / 3.1 | 1024 | 0 |
| Agent B | 0.914 | 0.914 | 0.917 | 5% | 0.8 / 2.2 | 1040 | 0 |
| Agent C | 0.937 | 0.833 | 0.845 | 0% | 4.9 / 6.4 | 1256 | 0 |
| majority | 0.932 | 0.918 | 0.924 | 0% | 8.3 / 10.7 | 3321 | 0 |
| judge | 0.936 | 0.918 | 0.924 | 0% | 9.6 / 17.2 | 3736 | 2 |
| weighted | 0.928 | 0.914 | 0.921 | 0% | 9.2 / 30.5 | 3815 | 2 |

Confidence and verifier:

| Strategy | Brier score | Calibration error | Wrong fields |
|---|---|---|---|
| majority | 0.067 | 0.051 | 22 |
| judge | 0.067 | 0.051 | 22 |
| weighted | 0.078 | 0.067 | 23 |

The verifier model judged 41 claims and was right about 33. It accepted 7 of the 15 false ones.

Field F1 by difficulty:

| System | easy (6) | inconsistent_total (1) | long (5) | look_alikes (24) | missing_fields (7) | scan_noise (6) |
|---|---|---|---|---|---|---|
| Agent A | 0.948 | 0.900 | 0.909 | 0.916 | 0.889 | 0.885 |
| Agent B | 0.931 | 0.900 | 0.860 | 0.910 | 0.870 | 0.879 |
| Agent C | 0.929 | 0.900 | 0.899 | 0.869 | 0.864 | 0.792 |
| majority | 0.948 | 0.900 | 0.911 | 0.919 | 0.899 | 0.887 |
| judge | 0.948 | 0.900 | 0.911 | 0.921 | 0.899 | 0.895 |
| weighted | 0.939 | 0.900 | 0.901 | 0.916 | 0.889 | 0.887 |
| oracle | 0.948 | 0.900 | 0.921 | 0.926 | 0.899 | 0.895 |
