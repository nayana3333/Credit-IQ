"""Train the CreditIQ models and write results.

    python train_models.py

Writes the model bundle to backend/artifacts/ (not committed) and the
evaluation results to backend/results/ (committed, so the numbers in the
README can be checked against them). Takes a few minutes: it is a single-thread
cross-validated search, kept single-threaded so results reproduce exactly.
"""

from ml.training import run

if __name__ == "__main__":
    run()
