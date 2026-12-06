import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, Layers, ListChecks, Scale, ShieldCheck } from "lucide-react";

import { api } from "../api";
import { startDemo } from "../auth";

const REPO = "https://github.com/nayana3333/Credit-IQ";

const FEATURES = [
  {
    icon: Scale,
    title: "A cut-off set by cost",
    text: "Approving someone who defaults costs far more than turning away someone who would have repaid. The cut-off sits where the expected cost is lowest, not at a default 50%.",
  },
  {
    icon: Layers,
    title: "A second opinion on every decision",
    text: "Logistic regression decides. A random forest scores the same application, and when the two disagree a person is asked to look.",
  },
  {
    icon: ListChecks,
    title: "Reasons in the application's own terms",
    text: "Each decision shows which fields pushed the risk up or down, such as savings, credit history or loan duration, not encoded columns.",
  },
  {
    icon: ShieldCheck,
    title: "A fairness audit that reports what it finds",
    text: "Age, sex and nationality are kept out of the models, then outcomes are compared by group anyway. The gap it finds is shown, not hidden.",
  },
];

const STEPS = [
  ["1", "Score", "Both models turn the application into a default risk."],
  ["2", "Compare with the cut-off", "The deciding model's risk is checked against the cost-based cut-off."],
  ["3", "Explain and cross-check", "Reasons are shown, and disagreement between the models flags the case for review."],
];

function Stat({ label, value, note }) {
  return (
    <div className="rounded-xl border border-[#E5E5E5] bg-white p-5">
      <p className="text-[11px] font-medium uppercase tracking-[0.08em] text-[#737373]">{label}</p>
      <p className="mt-2 text-[28px] font-semibold leading-none text-[#111111]">{value}</p>
      <p className="mt-2 text-[12px] leading-5 text-[#737373]">{note}</p>
    </div>
  );
}

function useEvidence() {
  const [evidence, setEvidence] = useState(null);

  useEffect(() => {
    let cancelled = false;
    Promise.all([api.get("/ml/metrics"), api.get("/ml/fairness")])
      .then(([metrics, fairness]) => {
        if (cancelled) return;
        const champion = metrics.data.policy.champion;
        const model = metrics.data.models[champion];
        const saving = metrics.data.comparison.cost_saving_vs_0_5;
        const ages = Object.values(fairness.data.groups.age).filter((group) => !group.too_small_to_judge);
        setEvidence({
          name: model.name,
          auc: model.test_auc,
          aucLow: model.test_auc_ci95[0],
          aucHigh: model.test_auc_ci95[1],
          cutoff: metrics.data.policy.thresholds[champion],
          saving: saving.observed,
          savingLow: saving.ci95[0],
          savingHigh: saving.ci95[1],
          testRows: metrics.data.dataset.test_rows,
          lowestRatio: Math.min(...ages.map((group) => group.approval_ratio_vs_highest)),
        });
      })
      .catch(() => {
        // The numbers are a bonus. Without them the section is simply left out.
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return evidence;
}

export default function Landing() {
  const [loading, setLoading] = useState(false);
  const [slow, setSlow] = useState(false);
  const [error, setError] = useState("");
  const evidence = useEvidence();

  const tryDemo = async () => {
    setLoading(true);
    setSlow(false);
    setError("");
    try {
      await startDemo({ onSlow: () => setSlow(true) });
      window.location.href = "/dashboard";
    } catch (e) {
      setError(e.response?.data?.error || "The demo could not start. Please try again in a moment.");
      setLoading(false);
      setSlow(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#FFFCF7] text-[#111111]">
      <a className="skip-link" href="#content">Skip to content</a>

      <header className="mx-auto flex max-w-6xl items-center justify-between px-5 py-5 sm:px-8">
        <Link to="/" className="text-[18px] font-semibold text-[#2554C7]" aria-label="CreditIQ home">
          Credit<span className="text-[#111111]">IQ</span>
        </Link>
        <nav aria-label="Account" className="flex items-center gap-2">
          <Link to="/login" className="ci-button-secondary">Sign in</Link>
          <button type="button" onClick={tryDemo} disabled={loading} className="ci-button disabled:opacity-60">
            Try the demo
          </button>
        </nav>
      </header>

      <main id="content" tabIndex={-1} className="outline-none">
        <section className="mx-auto grid max-w-6xl items-center gap-10 px-5 pb-16 pt-8 sm:px-8 lg:grid-cols-[1fr_1.1fr] lg:pt-14">
          <div>
            <p className="text-[12px] font-semibold uppercase tracking-[0.1em] text-[#2554C7]">Credit risk, explained</p>
            <h1 className="mt-4 text-[34px] font-semibold leading-[1.12] tracking-[-0.01em] sm:text-[44px]">
              Credit decisions you can explain.
            </h1>
            <p className="mt-5 max-w-xl text-[16px] leading-7 text-[#525252]">
              CreditIQ scores a loan application with two models, sets the approve or reject cut-off by what mistakes actually cost, and shows which fields drove the result.
            </p>

            <div className="mt-8 flex flex-wrap items-center gap-3">
              <button type="button" onClick={tryDemo} disabled={loading} className="ci-button h-11 px-5 text-[14px] disabled:opacity-60">
                {loading ? "Opening your sandbox..." : <>Try the demo <ArrowRight className="h-4 w-4" aria-hidden="true" /></>}
              </button>
              <Link to="/login" className="ci-button-secondary h-11 px-5 text-[14px]">Sign in</Link>
            </div>

            <p className="mt-4 max-w-xl text-[12px] leading-5 text-[#737373]" role="status">
              {slow
                ? "The free server was asleep and is waking up. This can take up to a minute."
                : "No sign-up. The demo opens a private sandbox with six scored sample applications, deleted after 24 hours."}
            </p>
            {error && <p role="alert" className="mt-3 rounded-lg border border-[#F3C6C3] bg-[#FBECEB] p-3 text-[13px] font-medium text-[#B91C1C]">{error}</p>}
          </div>

          <figure className="m-0">
            <img
              src="/decision-report.webp"
              width="1400"
              height="1372"
              alt="A decision report: the application is approved at 21.7% default risk against a 22% cut-off, the two models disagree so manual review is recommended, and each model's risk is shown against its cut-off."
              className="w-full rounded-xl border border-[#E5E5E5] shadow-[0_8px_24px_rgba(17,17,17,0.08),0_2px_6px_rgba(17,17,17,0.04)]"
              fetchPriority="high"
            />
            <figcaption className="mt-2 text-[12px] text-[#737373]">A decision report from the demo, where the two models disagree.</figcaption>
          </figure>
        </section>

        <section className="border-y border-[#EFEBE3] bg-white" aria-labelledby="what">
          <div className="mx-auto max-w-6xl px-5 py-14 sm:px-8">
            <h2 id="what" className="text-[24px] font-semibold tracking-[-0.01em]">What makes a decision defensible</h2>
            <div className="mt-8 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
              {FEATURES.map(({ icon: Icon, title, text }) => (
                <div key={title}>
                  <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-[#EAF0FD] text-[#2554C7]">
                    <Icon className="h-5 w-5" aria-hidden="true" />
                  </div>
                  <h3 className="mt-4 text-[15px] font-semibold">{title}</h3>
                  <p className="mt-2 text-[13px] leading-6 text-[#525252]">{text}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {evidence && (
          <section className="mx-auto max-w-6xl px-5 py-14 sm:px-8" aria-labelledby="evidence">
            <h2 id="evidence" className="text-[24px] font-semibold tracking-[-0.01em]">The evidence, with its limits</h2>
            <p className="mt-2 max-w-2xl text-[14px] leading-6 text-[#525252]">
              Read live from the training run. Only {evidence.testRows} applicants were held out for testing, so every interval is wide.
            </p>
            <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <Stat label={`${evidence.name} ROC-AUC`} value={evidence.auc.toFixed(2)} note={`95% interval ${evidence.aucLow.toFixed(2)} to ${evidence.aucHigh.toFixed(2)} on held-out data`} />
              <Stat label="Cost-based cut-off" value={`${Math.round(evidence.cutoff * 100)}%`} note="Reject at or above this default risk, instead of 50%" />
              <Stat label="Cost saved against 50%" value={evidence.saving.toFixed(0)} note={`Units, 95% interval ${evidence.savingLow.toFixed(0)} to ${evidence.savingHigh.toFixed(0)}, with a 5 to 1 cost ratio`} />
              <Stat label="Fairness flag" value={evidence.lowestRatio.toFixed(2)} note="Lowest age group's approval rate against the best group's. Below 0.80 is flagged for investigation" />
            </div>
            <p className="mt-4 text-[12px] leading-5 text-[#737373]">
              Trained on the public 1994 German Credit data, in Deutsche Marks. CreditIQ shows how to build and judge a credit decision. It is not a lending tool.{" "}
              <a className="font-medium text-[#2554C7] hover:underline" href={`${REPO}/blob/main/docs/MODEL_CARD.md`} target="_blank" rel="noreferrer">Read the model card</a>.
            </p>
          </section>
        )}

        <section className="border-t border-[#EFEBE3] bg-white" aria-labelledby="how">
          <div className="mx-auto max-w-6xl px-5 py-14 sm:px-8">
            <h2 id="how" className="text-[24px] font-semibold tracking-[-0.01em]">How a decision is made</h2>
            <ol className="mt-8 grid list-none gap-6 p-0 sm:grid-cols-3">
              {STEPS.map(([number, title, text]) => (
                <li key={number} className="flex gap-4">
                  <span className="flex h-8 w-8 flex-none items-center justify-center rounded-full bg-[#111111] text-[13px] font-semibold text-white" aria-hidden="true">{number}</span>
                  <div>
                    <h3 className="text-[15px] font-semibold">{title}</h3>
                    <p className="mt-1 text-[13px] leading-6 text-[#525252]">{text}</p>
                  </div>
                </li>
              ))}
            </ol>
            <div className="mt-10">
              <button type="button" onClick={tryDemo} disabled={loading} className="ci-button h-11 px-5 text-[14px] disabled:opacity-60">
                Try the demo <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-[#EFEBE3]">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-5 py-6 text-[12px] text-[#737373] sm:px-8">
          <p className="m-0">Built by Nayana S.</p>
          <p className="m-0 flex gap-4">
            <a className="hover:underline" href={REPO} target="_blank" rel="noreferrer">Source on GitHub</a>
            <a className="hover:underline" href={`${REPO}/blob/main/docs/DECISIONS.md`} target="_blank" rel="noreferrer">Design decisions</a>
          </p>
        </div>
      </footer>
    </div>
  );
}
