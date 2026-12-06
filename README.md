# CreditIQ

Credit risk decisions you can explain: two models score a loan application, a cost-based cut-off turns the score into approve or reject, and every decision shows the reasons behind it.

[![CI](https://github.com/nayana3333/Credit-IQ/actions/workflows/ci.yml/badge.svg)](https://github.com/nayana3333/Credit-IQ/actions/workflows/ci.yml)
![Python 3.13](https://img.shields.io/badge/python-3.13-3776AB?logo=python&logoColor=white)
![Flask 3](https://img.shields.io/badge/flask-3-black?logo=flask&logoColor=white)
![React 18](https://img.shields.io/badge/react-18-61DAFB?logo=react&logoColor=white)
![Docker](https://img.shields.io/badge/docker-ready-2496ED?logo=docker&logoColor=white)

**Live demo:** https://creditiq-oudr.onrender.com (free instance, so the first load after a quiet spell can take up to a minute; "Try the demo" needs no sign-up)

![CreditIQ home page](docs/screenshots/landing.png)

## What it does

A lender has to say yes or no to every application, and a plain "the model says 0.62" is not an answer. CreditIQ is the part around the model that makes it usable:

- **A cut-off chosen by cost, not by habit.** Approving someone who defaults costs far more than turning away someone who would have repaid. The UCI documentation puts it at 5 to 1, so the cut-off is the risk level where the expected cost is lowest (22%), not the default 50%.
- **A second opinion on every decision.** Logistic regression decides. A random forest scores the same application, and when the two disagree the application is flagged for a person to look at.
- **Reasons for every decision.** SHAP values show which fields pushed the risk up or down, in the application's own terms (credit history, savings, loan duration), not as encoded columns.
- **Sensitive fields kept out of the models, and the outcome audited anyway.** Age, sex and foreign-worker status are not model inputs. They are stored so approval rates can be compared by group, and the audit does find a gap (see [Fairness](#fairness)).
- **Results that can be checked.** Every number on the Analytics page is read from the training run in [`backend/results/`](backend/results), and CI retrains the models and fails if the numbers move.

## Results

German Credit data (1,000 applicants, 30% defaulted). 800 rows were used for training and model selection, 200 were held out and looked at once. Intervals are 95% bootstrap intervals.

| | Logistic regression (decides) | Random forest (second opinion) | XGBoost (benchmark only) |
| --- | ---: | ---: | ---: |
| ROC-AUC, held-out | 0.788 (0.71 to 0.86) | 0.784 | 0.794 |
| Cut-off chosen on training data | 22% | 24% | 18% |
| Applicants approved at that cut-off | 32% | 39% | 40.5% |
| Defaulters let through (of 60) | 9 | 9 | 9 |
| Good customers rejected (of 140) | 85 | 71 | 68 |
| Cost at the chosen cut-off | 130 | 116 | 113 |
| Cost at the usual 50% cut-off | 211 | 180 | 148 |

Cost is in relative units (a false approval counts 5, a false rejection counts 1). Three things to read carefully:

- **The three models are statistically tied.** The 95% interval for the cost gap between the random forest and logistic regression, measured on cross-validation, is -39 to 46. When two models cannot be told apart, the simpler and easier-to-explain one decides. The random forest looks cheaper on the 200 held-out rows, but the choice was made on the training data before those rows were opened.
- **The cost-based cut-off does help.** On the held-out rows, logistic regression at 22% costs 81 units less than at 50% (95% interval 28 to 138), and the interval stays above zero. The cut-off was chosen on the training data only, so this is not a result of tuning on the held-out rows.
- **Only 200 rows were held out, 60 of them defaulters.** Differences of a few points between models or cut-offs are noise at that size, and the Analytics page says so.

The data is the 1994 UCI German Credit set in Deutsche Marks. It shows how to build and judge a credit decision. It does not say what a lender should approve today.

## Fairness

Removing age, sex and foreign-worker status from the models costs almost nothing (logistic regression cost 414 with them, 413 without). That does not make the decisions equal across groups. On 5-fold out-of-sample predictions for all 1,000 applicants, applicants under 25 are approved at 53% of the rate of the best-treated age group, below the common four-fifths guideline. Other fields such as employment length and savings move with age, so dropping the field does not drop the effect.

This is reported as a flag to investigate, not as proof of unfair treatment: the audit cannot tell whether the gap reflects real differences in repayment risk. Groups with fewer than 50 applicants (foreign workers: 37 applicants who are not foreign workers) are shown but not judged.

## How a decision is made

```mermaid
flowchart LR
  A[Application form<br/>20 fields, 17 used by the models] --> P[Preprocessing<br/>inside each pipeline]
  P --> LR[Logistic regression<br/>champion]
  P --> RF[Random forest<br/>challenger]
  LR --> C{Risk below<br/>22% cut-off?}
  C -->|yes| Y[Approved]
  C -->|no| N[Rejected]
  LR --> S[SHAP reasons]
  LR -. disagree .-> R[Flag for manual review]
  RF -. disagree .-> R
```

The preprocessing lives inside each scikit-learn pipeline, so the API passes raw application fields and there is no separate scaler or encoder file that can drift out of sync with the model. The reasoning behind each choice is in [docs/DECISIONS.md](docs/DECISIONS.md), and what the models can and cannot be trusted for is in [docs/MODEL_CARD.md](docs/MODEL_CARD.md).

## Screenshots

| Decision report: two models, reasons, review flag | Analytics: how the models were judged |
| --- | --- |
| ![Decision report](docs/screenshots/decision-report.png) | ![Analytics](docs/screenshots/analytics.png) |

| Cost policy: how the cut-off is chosen | Fairness audit |
| --- | --- |
| ![Cost policy](docs/screenshots/business-impact.png) | ![Fairness](docs/screenshots/fairness.png) |

| What-if simulator | On a phone |
| --- | --- |
| ![Simulator](docs/screenshots/simulator.png) | <img src="docs/screenshots/mobile.png" alt="Decision report on a phone" width="260"> |

## Run it

**With Docker** (one container serves the API and the web app):

```bash
docker compose up --build
```

Open http://localhost:8080 and choose **Try the demo**. It opens a private sandbox with six sample applications scored by the real models, deleted after 24 hours. No account or password is needed.

**Without Docker** (Python 3.13 and Node 22):

```bash
# terminal 1: API on http://localhost:5000
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # Windows: copy .env.example .env
python train_models.py             # a few minutes; writes backend/artifacts and backend/results
flask --app run.py db upgrade
python run.py

# terminal 2: web app on http://localhost:5173
cd frontend
npm ci
npm run dev
```

Training is seeded and single-threaded, so it reproduces the committed numbers.

## API

Base path `/api/v1`. Everything except health, sign-in and the model results needs a bearer token.

| Method and path | Purpose |
| --- | --- |
| `POST /auth/demo` | Start a private demo sandbox |
| `POST /auth/register`, `POST /auth/login` | Accounts (password: 8+ characters with a digit) |
| `POST /ml/predict` | Score an application; `?save=false` scores without storing it |
| `POST /ml/simulate` | Score a what-if change to an application, never stored |
| `POST /ml/batch` | Score up to 100 applications (CSV upload in the UI) |
| `GET /ml/applications`, `GET /ml/applications/<id>` | Your applications and a full decision report |
| `GET /ml/metrics`, `GET /ml/business-impact`, `GET /ml/fairness` | The committed evaluation results |
| `POST /assistant/chat` | Ask about a decision. Answers from the stored decision; uses an LLM only if a key is configured |
| `GET /health` | `200` when the database and models are loaded, `503` otherwise |

## Quality checks

```bash
cd backend
pip install -r requirements-dev.txt
ruff check . && ruff format --check .
pytest --cov                        # coverage is gated at 85% in CI
```

GitHub Actions runs these on every push, plus:

- retrains the models and fails if the committed results change
- applies the database migrations to an empty database
- builds the frontend
- builds the Docker image, starts it with a database folder the app cannot write to, and runs [`scripts/smoke_test.py`](scripts/smoke_test.py) against the running container

## Project layout

```
backend/
  app/          Flask app: routes, models, config, demo sandbox
  ml/           schema, pipelines, cost policy, training, SHAP, model bundle
  results/      evaluation results written by training (committed)
  migrations/   Alembic schema migrations
  tests/        pytest suite
frontend/       React 18, Vite, Tailwind, Recharts
scripts/        smoke test and reproducibility check used by CI
docs/           model card, design decisions, deployment guide
```

## Deploying

The Docker image is the unit of deployment, and [`render.yaml`](render.yaml) describes it as one Render web service. See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for the steps, environment variables, and the free-tier limits (the service sleeps when idle and the first request takes about a minute; the built-in database is wiped on restart).

## Data and references

- Dua, D. and Graff, C. UCI Machine Learning Repository, Statlog (German Credit Data). The cost matrix used here is from its documentation.
- Khalid, S.R. (2025). Machine learning-based credit scoring: a comparative analysis of logistic regression and random forest models. *International Journal of Financial Management and Economics*, 8(2), 284-294.
- Teles, G. et al. (2019). Machine learning and decision support system on credit scoring. *Neural Computing and Applications*.
