| System | Field F1 (95% CI) | Difference to Agent C (95% CI) | Perfect documents | Invented values | Calls/doc | Seconds/doc |
|---|---|---|---|---|---|---|
| Agent A | 0.852 (0.810 to 0.889) | -0.016 (-0.061 to +0.024) | 4/30 | 5/21 | 1.0 | 1.1 |
| Agent B | 0.856 (0.822 to 0.890) | -0.013 (-0.049 to +0.019) | 5/30 | 5/21 | 1.0 | 0.7 |
| Agent C | 0.868 (0.833 to 0.905) | baseline | 8/30 | 0/21 | 1.0 | 1.1 |
| majority | 0.883 (0.851 to 0.913) | +0.014 (-0.017 to +0.043) | 6/30 | 3/21 | 3.0 | 3.0 |
| judge | 0.855 (0.816 to 0.896) | -0.014 (-0.047 to +0.018) | 7/30 | 7/21 | 3.9 | 3.2 |
| weighted | 0.886 (0.853 to 0.915) | +0.017 (-0.015 to +0.050) | 4/30 | 6/21 | 3.9 | 3.3 |
| oracle | 0.914 (0.884 to 0.943) | +0.046 (+0.020 to +0.071) | 11/30 | 0/21 | - | - |

What F1 hides:

| System | Precision | Recall | Accuracy | Invention rate | Seconds p50 / p95 | Tokens/doc | Fallbacks |
|---|---|---|---|---|---|---|---|
| Agent A | 0.846 | 0.859 | 0.852 | 24% | 1.1 / 1.3 | 1026 | 0 |
| Agent B | 0.852 | 0.859 | 0.852 | 24% | 0.6 / 0.8 | 1041 | 0 |
| Agent C | 0.907 | 0.833 | 0.845 | 0% | 1.1 / 1.4 | 1008 | 0 |
| majority | 0.884 | 0.881 | 0.879 | 14% | 2.7 / 3.4 | 3075 | 0 |
| judge | 0.847 | 0.862 | 0.848 | 33% | 3.0 / 3.7 | 3760 | 0 |
| weighted | 0.879 | 0.892 | 0.879 | 29% | 3.0 / 3.8 | 3856 | 0 |

Confidence and verifier:

| Strategy | Brier score | Calibration error | Wrong fields |
|---|---|---|---|
| majority | 0.084 | 0.059 | 35 |
| judge | 0.084 | 0.059 | 44 |
| weighted | 0.099 | 0.069 | 35 |

The verifier model judged 98 claims and was right about 53. It accepted 42 of the 57 false ones.

Field F1 by difficulty:

| System | easy (6) | inconsistent_total (1) | long (5) | look_alikes (24) | missing_fields (7) | scan_noise (6) |
|---|---|---|---|---|---|---|
| Agent A | 0.897 | 0.900 | 0.750 | 0.840 | 0.742 | 0.879 |
| Agent B | 0.922 | 0.800 | 0.821 | 0.838 | 0.812 | 0.828 |
| Agent C | 0.922 | 0.842 | 0.800 | 0.853 | 0.876 | 0.826 |
| majority | 0.922 | 0.900 | 0.842 | 0.872 | 0.830 | 0.862 |
| judge | 0.914 | 0.800 | 0.830 | 0.838 | 0.804 | 0.828 |
| weighted | 0.931 | 0.900 | 0.842 | 0.873 | 0.804 | 0.870 |
| oracle | 0.948 | 0.900 | 0.851 | 0.905 | 0.870 | 0.879 |
