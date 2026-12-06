# A five-minute tour

Open the app and choose **Try the demo**. It opens a private sandbox with six applications already scored by the real models, so there is nothing to type.

1. **Dashboard.** Six applications, three approved, one flagged because the two models disagree. The header says which model decides and how it scored on held-out data.
2. **Applications, then the flagged one.** The decision report shows both models side by side with their default risk against their own cut-offs, the reasons for each, and the application as submitted. The sensitive fields appear in a separate box labelled "Fairness monitoring only".
3. **Simulator.** Move the loan amount or the checking account status and watch both models' risk move against the cut-off. Nothing is saved.
4. **Analytics, Cost policy.** Change the cost of approving a defaulter from 5 to 1 and the logistic regression cut-off moves from 22% to 43%. This is the idea of the project: the cut-off is a business decision, and the model score alone does not make it.
5. **Analytics, Models and Fairness.** The intervals are wide because only 200 applicants were held out, and the page says so. The fairness tab flags the under-25 gap and says what the audit cannot conclude.
6. **Advisor.** Ask why a particular application was rejected. It answers from the stored decision.
7. **New application.** Fill the form to score a fresh applicant and open the report.
