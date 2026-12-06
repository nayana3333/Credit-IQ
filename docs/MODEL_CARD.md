# Model card: CreditIQ credit risk models

## Summary

Two models estimate the probability that a loan applicant will default. **Logistic regression** makes the decision. A **random forest** scores the same application as a cross-check, and the application is flagged for manual review when the two disagree. An XGBoost model is trained only as a benchmark and is never served.

This is a worked example of building and judging a credit decision on a public data set. It is not a system that should decide real loans.

## Intended use and out-of-scope use

| In scope | Out of scope |
| --- | --- |
| Learning and demonstrating how to turn a model score into a cost-aware, explainable decision | Deciding real loan applications |
| Comparing models by decision cost, with uncertainty, not by accuracy alone | Any population or time other than the one in the data |
| Showing how a fairness audit is run and what it can and cannot say | Treating the audit as a legal fairness assessment |

## Data

- **Source:** UCI Statlog (German Credit Data), 1,000 loan applicants from a German bank, 1994. Amounts are in Deutsche Marks.
- **Outcome:** 700 repaid, 300 defaulted (30%).
- **Fields:** 20 application fields. Seventeen are model inputs. Age, personal status (which encodes sex) and foreign-worker status are excluded from the models and kept for the fairness audit.
- **Split:** 800 rows for training and model selection, 200 held out. The split is stratified on the outcome and seeded. The held-out rows contain 60 defaulters.
- The SHA-256 of the data file is stored in `backend/results/metrics.json` and checked by a test, so the results always describe the file in the repository.

## Models and training

| | Logistic regression | Random forest |
| --- | --- | --- |
| Role | Decides | Second opinion |
| Preprocessing | One-hot categorical codes, log and scale the loan amount, scale other numbers | Same preprocessing |
| Hyperparameters | Regularisation strength, 7 values, chosen by 5-fold cross-validated ROC-AUC on the training rows | Tree count, depth and leaf size, 18 combinations, chosen the same way |
| Explanations | SHAP linear explainer | SHAP tree explainer |

Preprocessing is part of each scikit-learn pipeline and is fitted inside the cross-validation folds, so nothing from a validation fold leaks into the scaler or encoder. Neither model uses class weights: the 30% default rate is handled in the decision, through the cost-based cut-off, and not by distorting the training. Training is seeded and single-threaded and reproduces the committed results.

## Decision policy

The model gives a default probability. The cut-off that turns it into approve or reject is chosen to minimise expected cost on the training data, using 5-fold out-of-fold predictions, with the cost matrix from the UCI documentation: approving a defaulter costs 5, rejecting a good customer costs 1. The cut-offs are 22% (logistic regression) and 24% (random forest). The Analytics page lets a reader change the two costs and see the cut-off recomputed.

The cut-off is deliberately not tuned on the held-out rows. The cost curve on those rows has its lowest point at a somewhat higher cut-off, and that is reported rather than corrected, because choosing the cut-off by looking at the held-out rows would make the held-out result look better than it is.

## Performance

Held-out set of 200 applicants (60 defaulters). Intervals are 95% bootstrap intervals.

| | Logistic regression | Random forest | XGBoost (benchmark) |
| --- | ---: | ---: | ---: |
| ROC-AUC | 0.788 (0.71 to 0.86) | 0.784 (0.71 to 0.85) | 0.794 (0.72 to 0.86) |
| Brier score | 0.165 | 0.165 | 0.158 |
| Cut-off | 22% | 24% | 18% |
| Cost at the cut-off | 130 | 116 | 113 |
| Cost at 50% | 211 | 180 | 148 |

How to read it:

- The models are statistically tied. The 95% interval of the cross-validated cost difference between the random forest and logistic regression is -39 to 46, which includes zero. The rule is: logistic regression decides unless the random forest is clearly cheaper. It was not.
- The cost-based cut-off saves 81 units against 50% for logistic regression on the held-out rows (95% interval 28 to 138).
- With 200 rows, AUC intervals are about 0.15 wide. Ranking the three models by their point estimates would be reading noise.

## Explanations

SHAP values are computed per model and summed from the encoded columns back to the original application fields, so a reason reads "Credit history" and not "credit_history_A34". Tests check that the contributions plus the baseline add up exactly to the logistic regression output and to the random forest's predicted probability.

**A pattern in the data that surprises people.** In this data set, applicants with credit history code A34 ("critical account or credits elsewhere") default at 17%, the lowest of the five categories, while applicants who have never borrowed or repaid everything (A30, A31) default at about 60%. The models learn this and the explanations report it faithfully, so a "critical account" can show up as a reason to approve. It is a property of this 1994 sample, and the data does not say why. It should not be read as a general rule about credit risk.

## Fairness

- **By design:** age, sex and foreign-worker status are not model inputs. Excluding them costs almost nothing in cross-validated cost (logistic regression 414 with, 413 without).
- **By audit:** approval rates are compared across groups on out-of-fold predictions for all 1,000 applicants, using the four-fifths guideline as a screening threshold.
- **Finding:** applicants under 25 are approved at 53% of the rate of the best-treated age group (22.8% against 42.8%). That is below 80%, and the audit flags it. Employment length and savings correlate with age, so removing the field does not remove the effect.
- **What the audit cannot say:** whether the gap reflects a real difference in repayment risk or something the models should not be doing. Of those approved, under-25 applicants defaulted at 11.8%, against 8.6% for the 40-and-over group, so the approved under-25 applicants were not safer.
- Groups with fewer than 50 applicants are shown but not judged. Foreign workers are 963 of 1,000 applicants, so the 37 who are not are too few to compare against.

## Limitations

- 1994 German data in Deutsche Marks. Loan sizes, products, regulation and borrower behaviour have changed.
- 1,000 rows, 200 held out. The uncertainty is wide, and the Analytics page shows it.
- Rejected applicants have no outcome in this data, so the models can say nothing about the people a past policy turned away (reject inference is not attempted).
- The 5-to-1 cost ratio is the data set's own. A real lender would use its own loss given default, margin and cost of a lost customer.
- Probabilities are not recalibrated after training. The Calibration tab shows predicted against observed default rates on the 200 held-out rows, in five bins, which is coarse.
- No monitoring for drift. A deployed version would track the score distribution and the default rate by cohort.
- The advisor is a convenience. Without an LLM key it answers from the stored decision; with one, its answers are model output about a model decision and should not be treated as a source.
