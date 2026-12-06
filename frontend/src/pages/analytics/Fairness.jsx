import { percent } from "../../creditFeatures";

const panel = "rounded-lg border border-[#E5E5E5] bg-white p-5";
const FOUR_FIFTHS = 0.8;

export default function Fairness({ fairness }) {
  if (!fairness) return <p className="rounded-lg border border-[#E5E5E5] bg-white p-4 text-sm text-[#737373]">The fairness audit could not be loaded.</p>;

  const flagged = [];
  Object.entries(fairness.groups).forEach(([attribute, groups]) => {
    Object.entries(groups).forEach(([group, stats]) => {
      if (!stats.too_small_to_judge && stats.approval_ratio_vs_highest < FOUR_FIFTHS) flagged.push({ attribute, group, ratio: stats.approval_ratio_vs_highest });
    });
  });
  const price = fairness.price_of_excluding_sensitive_features;

  return (
    <div className="space-y-5">
      <section className={panel}>
        <h2 className="text-base font-semibold text-[#111111]">What was done</h2>
        <p className="mt-2 text-sm leading-6 text-[#404040]">
          Age, sex (from personal status) and foreign-worker status are removed from the models, so they cannot be used directly. They are still stored so the outcomes can be audited by group, which is what this page shows.
          The audit uses {fairness.method}.
        </p>
        <h3 className="mt-4 text-sm font-semibold text-[#111111]">Did removing them cost accuracy?</h3>
        <div className="mt-2 overflow-x-auto">
          <table className="w-full min-w-[520px] text-sm">
            <thead className="text-left text-[#737373]"><tr><th className="py-2">Model</th><th>AUC with</th><th>AUC without</th><th>Cost with</th><th>Cost without</th></tr></thead>
            <tbody>
              {Object.entries(price).map(([kind, row]) => (
                <tr key={kind} className="border-t border-[#F7F5F0]">
                  <td className="py-2 font-semibold uppercase">{kind}</td>
                  <td>{row.with_sensitive.cv_auc.toFixed(3)}</td>
                  <td>{row.without_sensitive.cv_auc.toFixed(3)}</td>
                  <td>{row.with_sensitive.cv_cost}</td>
                  <td>{row.without_sensitive.cv_cost}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-2 text-xs leading-5 text-[#737373]">Cost barely moves, so excluding the three fields is nearly free here.</p>
      </section>

      <section className={`${panel} ${flagged.length ? "border-[#F3DDB2] bg-[#FDF3E6]" : ""}`}>
        <h2 className="text-base font-semibold text-[#111111]">{flagged.length ? "A gap remains" : "No large gap found"}</h2>
        {flagged.length ? (
          <p className="mt-2 text-sm leading-6 text-[#404040]">
            {flagged.map((f) => `For ${f.attribute}, the "${f.group}" group is approved at ${percent(f.ratio)} of the best-treated group's rate`).join("; ")}.
            That is below the common four-fifths (80%) rule of thumb. Removing a field does not remove its effect when other fields, such as employment length or savings, move with it.
            This is a flag for investigation, not proof of unfair treatment: the audit cannot tell whether the gap reflects real differences in repayment risk or something the models should not be doing.
          </p>
        ) : (
          <p className="mt-2 text-sm text-[#404040]">Every group with at least 50 applicants is approved at 80% or more of the best-treated group's rate.</p>
        )}
      </section>

      {Object.entries(fairness.groups).map(([attribute, groups]) => (
        <section key={attribute} className="overflow-x-auto rounded-lg border border-[#E5E5E5] bg-white">
          <h3 className="p-4 pb-2 text-sm font-semibold text-[#111111] first-letter:uppercase">{attribute}</h3>
          <table className="w-full min-w-[640px] text-sm">
            <thead className="bg-[#FFFCF7] text-left text-[#737373]">
              <tr><th className="p-3">Group</th><th>Applicants</th><th>Approved</th><th>Ratio vs best group</th><th>Defaulted, of approved</th><th>Good customers approved</th></tr>
            </thead>
            <tbody>
              {Object.entries(groups).map(([group, s]) => {
                const small = s.too_small_to_judge;
                const low = !small && s.approval_ratio_vs_highest < FOUR_FIFTHS;
                return (
                  <tr key={group} className="border-t border-[#F7F5F0]">
                    <td className="p-3 font-medium first-letter:uppercase">{group}{small && <span className="ml-2 text-xs font-normal text-[#737373]">too few to judge</span>}</td>
                    <td>{s.applicants}</td>
                    <td>{percent(s.approval_rate, 1)}</td>
                    <td className={low ? "font-semibold text-[#B45309]" : ""}>{small ? "-" : s.approval_ratio_vs_highest.toFixed(2)}</td>
                    <td>{s.default_rate_among_approved === null ? "-" : percent(s.default_rate_among_approved, 1)}</td>
                    <td>{percent(s.good_customers_approved, 1)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </section>
      ))}
    </div>
  );
}
