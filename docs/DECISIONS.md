# Design decisions

Each entry says what was chosen, what it was chosen over, and why. Numbers come from [`backend/results/`](../backend/results).

## Modelling

### The cut-off comes from cost, not from 50%

A model outputs a probability. Rejecting at 50% treats both mistakes as equal, but the UCI documentation prices approving a defaulter at 5 and rejecting a good customer at 1. The cut-off is the probability that minimises expected cost on out-of-fold training predictions: 22% for logistic regression. On the held-out rows that costs 130 against 211 at 50%, a saving of 81 (95% interval 28 to 138). The price is more rejected good customers (85 of 140 against 6), which is what a 5-to-1 cost ratio means in practice. Lenders with different costs get a different cut-off; the Analytics page recomputes it live.

**Rejected:** accuracy at 50%. Accuracy rewards the model for approving almost everyone, because 70% of applicants repay.

### The cut-off is not tuned on the held-out rows

The held-out cost curve bottoms out near 30%, not 22%. Moving the cut-off there would improve the reported number and make it dishonest. The cut-off is fixed from training data and the gap is shown on the Analytics page.

### Logistic regression decides, the random forest cross-checks

On cross-validation the two models' costs differ by 3 units, with a 95% interval of -39 to 46. They cannot be separated. The rule written into the training code is: logistic regression decides unless the forest is clearly cheaper, meaning the whole interval is below zero. Ties go to the model a credit officer can read off coefficients and a regulator can audit. The forest is kept as a second opinion, and disagreement between the two (they straddle their own cut-offs differently) flags the application for a person.

**Rejected:** picking the model with the best held-out number. On 200 rows, with 60 defaulters, that picks noise.

### XGBoost is benchmarked and not served

It scores best by point estimate on the held-out rows (AUC 0.794, cost 113), and its cross-validated cost difference from the champion is inside the noise (-25, interval -68 to 22). Serving a third model would add memory and an explanation path for no demonstrable gain.

### Preprocessing lives inside the pipeline

Each model is one scikit-learn `Pipeline` taking the raw application fields. Scalers and encoders are fitted inside every cross-validation fold, so no validation data leaks into them, and the API has no separate preprocessing artifact that can fall out of sync with the model.

Categorical codes are one-hot encoded and not mapped to integers: codes such as A11 to A14 have no reliable numeric order, and integers would hand a linear model an order that does not exist.

### No class weights

The 30% default rate is a property of the population. Re-weighting classes during training distorts the probabilities. The imbalance is handled where it belongs, in the decision cut-off.

### Reasons are shown per application field

SHAP is computed on the encoded columns and summed back to the original 17 fields, so a reason reads "Savings balance +0.20" and not four one-hot columns. Tests check that the contributions add up to the model output, so the chart is a decomposition and not an illustration.

## Fairness

### Exclude the sensitive fields, then audit anyway

Age, sex and foreign-worker status are not model inputs. They are stored with each application so outcomes can be compared by group. Excluding them did not cost accuracy (cost 414 with, 413 without), but it did not equalise outcomes either: under-25 applicants are approved at 53% of the best group's rate. That is reported on the Analytics page and in the model card as a flag to investigate, with the reminder that the audit cannot say whether the gap is a real risk difference.

Groups under 50 applicants are shown and not judged. An earlier version compared everyone against the group with the highest rate, which was 37 applicants and produced a misleading ratio.

## Engineering

### One container serves the API and the web app

The first deployment ran the API and a static React build as two services. The static build had the API address baked in at build time, and that address was wrong: the platform had added a suffix to the API service's name, so every call went to a host that did not exist and only the page itself loaded, while the API was healthy the whole time. A second weakness sat in the API: its SQLite path pointed at `/data`, a folder that exists only when a persistent disk is mounted, and an unwritable database folder was fatal at start.

Now Flask serves the built React app and the API from one origin. There is no address to bake in, no cross-origin configuration and one thing to deploy. The Docker build trains the models in the image so the model files always match the pinned library versions.

**Trade-off:** the web app and API scale together. For a demo that is the right trade.

### The app stays up when its database folder is not writable

If a SQLite path cannot be created or written, the app logs a warning and falls back to a temporary folder, and data lasts until restart. The health endpoint reports the database and the models separately and returns 503 when either is missing, so a platform health check fails loudly instead of the app serving errors. CI reproduces the original fault by starting the container with `DATABASE_URL` pointing at an unwritable folder.

### Missing models are an error, not a fallback

If the model bundle is absent, the API reports it and the health check fails. It does not substitute a hard-coded or random scorer, because a credit decision from a stand-in model is worse than no decision.

### Each demo visitor gets a private sandbox

"Try the demo" creates a throwaway user with six sample applications and deletes it after 24 hours. The earlier approach, a shared account with a password printed in the README, let any visitor see and change what the previous visitor had done. Application endpoints check ownership on every read, so one user's application ids cannot be read by another.

### Rate limits count visitors, not the proxy

Behind a platform's reverse proxy every request arrives from one address. The app trusts one proxy hop in production (`TRUSTED_PROXY_HOPS`), so limits apply per visitor. Static files and the health check are exempt, sign-in, demo and advisor routes have stricter limits of their own, and a limited request gets a JSON 429.

### One worker, four threads

The running worker peaked at about 330 MB in testing, and the free tier has 512 MB. A second worker process would load a second copy. Threads share one copy and are enough for a demo workload.

### Secrets are checked at start

In production the app refuses to start unless `SECRET_KEY` and `JWT_SECRET_KEY` are set to random values of at least 32 characters. API keys live only in the host's environment settings.

### The advisor answers from the stored decision

With no LLM key, the advisor builds answers from the stored decision report: the decision, the cut-off, the reasons and, when the models disagree, which way. With a key, the same report is given to the LLM as context. The advisor never makes the decision.

## What would come next

- Monitoring for score drift and default rates by cohort.
- A second data set from a recent market, and a check on how stable the findings are across both.
- Reject inference, to say something about applicants the past policy turned away.
- Role-based access and an audit log for who changed a decision.
- A real database with backups instead of the free-tier file database.
