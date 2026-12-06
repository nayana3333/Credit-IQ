<div align="center">
  <img src="frontend/public/favicon.svg" width="72" alt="CreditIQ">
  <h1>CreditIQ</h1>
  <p><b>Credit decisions you can explain: a cost-based cut-off, a second opinion on every application, reasons for every decision and a fairness audit.</b></p>
  <p>
    <a href="https://github.com/nayana3333/Credit-IQ/actions/workflows/ci.yml"><img src="https://github.com/nayana3333/Credit-IQ/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
    <a href="https://creditiq-oudr.onrender.com"><img src="https://img.shields.io/badge/live%20demo-Render-0f7a52" alt="live demo"></a>
    <img src="https://img.shields.io/badge/tests-105-2554c7" alt="105 tests">
    <img src="https://img.shields.io/badge/coverage-92%25-2554c7" alt="92% coverage">
    <img src="https://img.shields.io/badge/python-3.13-3776AB?logo=python&logoColor=white" alt="Python 3.13">
    <img src="https://img.shields.io/badge/docker-ready-2496ED?logo=docker&logoColor=white" alt="Docker">
    <img src="https://img.shields.io/badge/data-UCI%20German%20Credit-555" alt="UCI German Credit data">
  </p>
  <p>
    <a href="https://creditiq-oudr.onrender.com"><b>Live app</b></a> &nbsp;·&nbsp;
    <a href="#see-it-in-two-minutes">2-minute tour</a> &nbsp;·&nbsp;
    <a href="#results-at-a-glance">Results</a> &nbsp;·&nbsp;
    <a href="#how-a-decision-is-made">How it decides</a> &nbsp;·&nbsp;
    <a href="#fairness">Fairness</a> &nbsp;·&nbsp;
    <a href="#for-developers-plug-it-in">API</a> &nbsp;·&nbsp;
    <a href="docs/MODEL_CARD.md">Model card</a> &nbsp;·&nbsp;
    <a href="docs/DECISIONS.md">Design decisions</a> &nbsp;·&nbsp;
    <a href="#what-is-built-and-where-it-stops">Limits</a>
  </p>
  <sub>Built by Nayana S</sub>
</div>

<br>

<p align="center">
  <a href="https://creditiq-oudr.onrender.com"><img src="docs/screenshots/landing.png" width="860" alt="CreditIQ home page with a sample decision report in which the two models disagree"></a>
  <br>
  <sub><a href="https://creditiq-oudr.onrender.com">Open the live app</a> and press <b>Try the demo</b>. No sign-up. It runs on a free instance, so the first load after a quiet spell can take up to a minute.</sub>
</p>

## The problem

A lender has to say yes or no to every application, and a bare "the model says 0.62" is not an answer. Three things are missing: where to draw the line, why this applicant landed on one side of it, and whether the model treats groups of applicants differently.

Take one application from the demo: a 3,000 DM, 24-month loan for a new car, checking account below 0 DM, critical credit history, no known savings. Logistic regression puts the default risk at 18.5%, under its 22% cut-off, so the application is approved. The random forest says 24.2%, over its 24% cut-off, so it would reject. The app does not hide the disagreement: it approves, because logistic regression decides, flags the application for a person to look at, and shows the five fields that moved the score most (checking account status, savings balance, credit history, loan purpose, installment rate).

**Who it is for:** credit and risk teams who must explain every decision, the people who audit them, and applicants, who deserve clear reasons.

## What CreditIQ does

- **A cut-off chosen by cost, not by habit.** Approving someone who defaults costs far more than turning away someone who would have repaid. The UCI documentation puts it at 5 to 1, so the cut-off is the risk level where the expected cost is lowest (22%), not the default 50%.
- **A second opinion on every decision.** Logistic regression decides. A random forest scores the same application, and when the two disagree the application is flagged for a person to look at.
- **Reasons for every decision.** SHAP values show which fields pushed the risk up or down, in the application's own terms (credit history, savings, loan duration), not as encoded columns.
- **Sensitive fields kept out of the models, and the outcome audited anyway.** Age, sex and foreign-worker status are not model inputs. They are stored so approval rates can be compared by group, and the audit does find a gap (see [Fairness](#fairness)).
- **Results that can be checked.** Every number on the Analytics page is read from the training run in [`backend/results/`](backend/results), and CI retrains the models and fails if the numbers move.

### What to check, and where to see it

| The claim | See it in the live app | Code | Checked by tests |
| --- | --- | --- | --- |
| The cut-off comes from cost, and moves when the costs change | **Analytics**, tab **Cost policy**: change the 5 and the 1 and watch the cut-off move | `ml/policy.py` | `test_policy`, `test_business_impact` |
| Two models score every application, and disagreement is flagged | **Applications**: open the one marked **Review** | `ml/bundle.py`, `app/routes/ml.py` | `test_predict` |
| Every decision has reasons that add up | The reasons chart on a decision report | `ml/explain.py` | `test_explanations` (contributions plus baseline equal the model output) |
| Age, sex and foreign-worker status never change a score | **Analytics**, tab **Fairness** | `ml/schema.py` | `test_predict` |
| Every headline number carries its uncertainty | **Analytics**, tab **Models**: 95% bootstrap intervals | `ml/training.py` | `test_results` |
| The numbers can be reproduced | Retraining gives the committed results | `scripts/check_reproducible.py` | `test_results`, `test_readme_numbers` |
| Impossible input is refused, not guessed | The new-application form and `POST /ml/predict` | `ml/schema.py` | `test_predict`, `test_frontend_contract` |
| One user cannot read another's applications | Sign in as two users | `app/routes/ml.py` | `test_auth`, `test_assistant` |
| It runs the way it is shipped | The live app | `Dockerfile`, `render.yaml` | CI starts the container and runs `scripts/smoke_test.py` |

## Results at a glance

German Credit data (1,000 applicants, 30% defaulted). 800 rows were used for training and model selection, 200 were held out and looked at once. Intervals are 95% bootstrap intervals.

| Cost at the usual 50% cut-off | Cost at the chosen 22% cut-off | Defaulters caught (of 60) | Good applicants rejected (of 140) |
| :---: | :---: | :---: | :---: |
| **211** | **130**, a saving of 81 | **51** | **85** |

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

## See it in two minutes

Open the [live app](https://creditiq-oudr.onrender.com), press **Try the demo**, then:

1. **Applications**: open the one marked **Review**. The two models disagree, so the app asks for a person.
2. **Analytics**, tab **Cost policy**: change the cost of approving a defaulter from 5 to 10 and watch the cut-off move.
3. **Analytics**, tab **Fairness**: find the under-25 row.
4. **Simulator**: drag the loan duration and watch the risk cross each model's cut-off line.

<p align="center"><img src="docs/screenshots/tour.gif" width="860" alt="A short tour: the home page, the demo dashboard, a decision report, the Analytics tabs and the what-if simulator"></p>

<table>
<tr>
<td width="50%"><img src="docs/screenshots/decision-report.png" alt="Decision report"><br><b>Decision report.</b> Both models, the reasons, and the review flag when they disagree.</td>
<td width="50%"><img src="docs/screenshots/analytics.png" alt="Analytics"><br><b>Analytics.</b> How the models were judged, with intervals and the rule that picked the champion.</td>
</tr>
<tr>
<td><img src="docs/screenshots/business-impact.png" alt="Cost policy"><br><b>Cost policy.</b> How the cut-off is chosen, and what it saves against 50%.</td>
<td><img src="docs/screenshots/fairness.png" alt="Fairness audit"><br><b>Fairness audit.</b> Approval rates by group on out-of-sample predictions.</td>
</tr>
<tr>
<td><img src="docs/screenshots/simulator.png" alt="What-if simulator"><br><b>What-if simulator.</b> How the risk moves as one field changes. Nothing is saved.</td>
<td align="center"><img src="docs/screenshots/mobile.png" width="220" alt="Decision report on a phone"><br><b>Works on a phone.</b></td>
</tr>
</table>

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

### How the numbers are produced

```mermaid
flowchart LR
  D[UCI German Credit<br/>1,000 rows, SHA-256 stored] --> S[Stratified 80/20 split<br/>seed 42]
  S --> T[Tune on the 800 rows<br/>5-fold GridSearchCV]
  T --> O[Out-of-fold predictions]
  O --> K[Cost-based cut-off<br/>and champion rule]
  T --> H[Score the 200 held-out rows once<br/>bootstrap intervals]
  D --> F[Fairness audit<br/>5-fold predictions, all 1,000 rows]
  K --> R[("backend/results/*.json")]
  H --> R
  F --> R
  R --> A[Analytics page and API]
  R --> X[README numbers test]
  R --> Y[CI reproducibility check]
```

The cut-off and the champion are chosen on the 800 training rows only. The 200 held-out rows are scored once, at the end.

## Fairness

Removing age, sex and foreign-worker status from the models costs almost nothing (logistic regression cost 414 with them, 413 without). That does not make the decisions equal across groups. On 5-fold out-of-sample predictions for all 1,000 applicants, applicants under 25 are approved at 53% of the rate of the best-treated age group (22.8% against 42.8% for those 40 and over), below the common four-fifths guideline. Women and men are approved at almost the same rate (36.8% and 37.0%). Other fields such as employment length and savings move with age, so dropping the field does not drop the effect.

This is reported as a flag to investigate, not as proof of unfair treatment: the audit cannot tell whether the gap reflects real differences in repayment risk. Groups with fewer than 50 applicants (foreign workers: 37 applicants who are not foreign workers) are shown but not judged.

## For developers: plug it in

Base path `/api/v1`. Everything except health, sign-in, scoring and the model results needs a bearer token.

| Method and path | Purpose |
| --- | --- |
| `POST /auth/demo` | Start a private demo sandbox |
| `POST /auth/register`, `POST /auth/login` | Accounts (password: 8+ characters with a digit) |
| `POST /ml/predict` | Score an application; `?save=false` scores without storing it |
| `POST /ml/simulate` | Score a what-if change to an application, never stored |
| `POST /ml/batch` | Score up to 100 applications (CSV upload in the UI) |
| `GET /ml/applications`, `GET /ml/applications/<id>` | Your applications and a full decision report |
| `GET /ml/metrics`, `GET /ml/business-impact`, `GET /ml/fairness` | The committed evaluation results (`business-impact` takes your own costs as query parameters) |
| `GET /dashboard` | Totals and recent applications for the signed-in user |
| `POST /assistant/chat` | Ask about a decision. Answers from the stored decision; uses an LLM only if a key is configured |
| `GET /health` | `200` when the database and models are loaded, `503` otherwise |

Try it from any terminal. This scores the application from the example above against the live app and stores nothing:

```sh
curl -s -X POST "https://creditiq-oudr.onrender.com/api/v1/ml/predict?save=false" \
  -H "Content-Type: application/json" \
  -d '{"checking_status":"A11","duration":24,"credit_history":"A34","purpose":"A40","credit_amount":3000,
       "savings_status":"A65","employment":"A73","installment_rate":2,"other_parties":"A101","residence_since":2,
       "property_magnitude":"A121","other_payment_plans":"A143","housing":"A152","existing_credits":1,
       "job":"A173","num_dependents":1,"own_telephone":"A192"}'
```

The reply holds both models' default probability, cut-off and decision, the final decision, the SHAP reasons and a `needs_review` flag. For this application: logistic regression 0.185 (approve), random forest 0.242 (reject), `needs_review: true`. Impossible values get a `400` that names the field. Codes are the UCI codes (for example `A11` is a checking account below 0 DM); the full list is in [`backend/ml/schema.py`](backend/ml/schema.py).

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

## Quality checks

```bash
cd backend
pip install -r requirements-dev.txt
ruff check . && ruff format --check .
pytest --cov                        # 105 tests, 92% coverage, gated at 85% in CI
```

GitHub Actions runs these on every push and pull request, plus:

- retrains the models and fails if the committed results change
- applies the database migrations to an empty database
- builds the frontend
- builds the Docker image, starts it with a database folder the app cannot write to, and runs [`scripts/smoke_test.py`](scripts/smoke_test.py) against the running container

Some of the tests check more than "returns 200": the SHAP contributions plus the baseline must equal the model output, every number in this README must match `backend/results/`, a migration test upgrades an old database and checks the rows survive, and behind a proxy each visitor gets their own rate limit.

### Built for production use

| Area | What is in place |
| --- | --- |
| Accounts | Passwords stored as salted hashes; one-hour JWTs; the same message for a wrong password and an unknown email |
| Abuse limits | Per-route rate limits (register 5 per minute, login 10 per minute, demo 20 per hour, advisor 30 per hour), a 1 MB request limit, batches capped at 100 rows |
| Data access | Every application lookup filters on the signed-in user; other people's records return 404 |
| Input | One schema module drives training, the API and the tests; unknown codes and out-of-range numbers are refused |
| Browser | Content-Security-Policy with `script-src 'self'`, `X-Frame-Options: DENY`, `nosniff`, Referrer-Policy, Permissions-Policy, HSTS in production, `no-store` on API replies |
| Secrets | Production refuses to start without `SECRET_KEY` and `JWT_SECRET_KEY` of 32 or more characters; none are in the repository |
| Container | Multi-stage image, non-root user, health check, migrations run on start; an unwritable database folder falls back to a temp directory instead of crashing |
| Operations | A request id on every response, one-line logs, and a health endpoint that answers `503` when the database or the models are unavailable |

## What is built, and where it stops

Every claim, the evidence behind it, and its limit. **Built** means implemented and measured; **partial** means it works with a stated gap.

| # | Claim | Status | Evidence | Limit |
| --- | --- | --- | --- | --- |
| 1 | A cost-based cut-off costs less than 50% | built | [`metrics.json`](backend/results/metrics.json): saving of 81 on the held-out rows (95% interval 28 to 138) | The 5-to-1 cost is the data set's assumption, not a real lender's; only 200 rows were held out |
| 2 | Logistic regression is a fair choice for champion | built | The cost gap to the random forest is -39 to 46 (cross-validated), so the models are tied; the rule is in the code and tested | A tie decided by simplicity, not a proven win |
| 3 | Two models flag cases a person should look at | partial | `ml/bundle.py`, `test_predict` | The flag marks disagreement between the models. It is not a measured probability that the decision is wrong |
| 4 | Reasons for every decision | built | `ml/explain.py`; `test_explanations` checks the pieces add up | SHAP explains the model, not the world: in this 1994 sample a "critical account" lowers the risk, which is a property of the data |
| 5 | Sensitive fields are not inputs, and the outcome is audited | built | [`fairness.json`](backend/results/fairness.json), `test_results` | The audit finds a gap for under-25s (ratio 0.53) and cannot say why |
| 6 | The probabilities mean what they say | partial | Calibration tab, five bins on the held-out rows | Coarse (about 40 applicants a bin) and not recalibrated afterwards |
| 7 | The results can be reproduced | built | Seeded, single-threaded training; the data's SHA-256 is stored; CI retrains and compares with a tolerance of 0.005 | Tied to the pinned library versions; the model bundle refuses to load under another scikit-learn version |
| 8 | A safe public demo | built | Private sandbox per visitor, deleted after 24 hours; rate limits; ownership checks | Free hosting: the instance sleeps, and registered accounts are wiped when it restarts (the demo sandbox is recreated) |
| 9 | An advisor that explains a stored decision | partial | Grounded on the saved record, falls back to a rule-based answer; `test_assistant` | No formal evaluation of the language model's answers |

**Not built:** a real lender's costs and data, reject inference (nothing is known about applicants who were turned away), drift monitoring, recalibration of the probabilities, PR-AUC, frontend component tests, and PostgreSQL by default (set `DATABASE_URL` to use it).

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
docs/           model card, design decisions, deployment guide, screenshots
```

## Documentation

| Document | What is in it |
| --- | --- |
| [Model card](docs/MODEL_CARD.md) | The data, intended use, metrics, fairness findings and limits |
| [Design decisions](docs/DECISIONS.md) | Why each choice was made, including what failed on the first deploy |
| [Deployment guide](docs/DEPLOYMENT.md) | Environment variables, Render steps and the free-tier limits |
| [Demo guide](docs/DEMO_GUIDE.md) | A short route through the app |

## Deploying

The Docker image is the unit of deployment, and [`render.yaml`](render.yaml) describes it as one Render web service. See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for the steps, environment variables, and the free-tier limits (the service sleeps when idle and the first request takes about a minute; the built-in database is wiped on restart).

## Built with

| What | Used for |
| --- | --- |
| scikit-learn 1.9, XGBoost 3.4, SHAP 0.54, NumPy, pandas, SciPy | Models, tuning, explanations, statistics |
| Flask 3, SQLAlchemy, Alembic, Flask-JWT-Extended, Flask-Limiter, marshmallow | API, database, migrations, authentication, rate limits, validation |
| React 18, Vite 5, Tailwind 3, react-router-dom, Recharts, papaparse | Web app, charts, CSV upload |
| Docker, gunicorn, Render | Packaging and hosting |
| pytest, ruff, GitHub Actions | Tests, lint and format, CI |
| UCI Statlog German Credit data | Training and evaluation data |

## Data and references

- Dua, D. and Graff, C. UCI Machine Learning Repository, Statlog (German Credit Data). The cost matrix used here is from its documentation.
- Khalid, S.R. (2025). Machine learning-based credit scoring: a comparative analysis of logistic regression and random forest models. *International Journal of Financial Management and Economics*, 8(2), 284-294.
- Teles, G. et al. (2019). Machine learning and decision support system on credit scoring. *Neural Computing and Applications*.
