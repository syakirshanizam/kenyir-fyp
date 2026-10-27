# User Acceptance Testing (UAT) Plan

Kenyir Hydropower Dashboard: Rainfall-Driven Hydropower Generation Prediction (Final Year Project, UTP)

## 1. Purpose

UAT checks whether people outside the project can use the dashboard for the jobs it was built for:

- explore rainfall and generation trends,
- compare the three models (MLR, Random Forest, XGBoost) on the test period,
- get a generation prediction from rainfall values they enter.

It also checks that users understand the generation figures are **synthetic** (produced by a water-balance simulation calibrated to Kenyir's published ~1,600 GWh/yr), not measured station output.

UAT is not a test of model accuracy. Accuracy is covered by the test-set metrics (RMSE, MAE, R²) and by `tests/test_pipeline.py`.

## 2. Testers

- **Number:** 5 to 10 people. Five testers usually find most usability problems; more gives steadier average scores.
- **Who:** UTP students and staff. Aim for a mix:
  - at least 2 from outside civil/electrical engineering (non-experts),
  - at least 1 with some background in hydrology, power systems or data analysis (domain check).
- **Not eligible:** anyone who helped build the dashboard.
- **Identity:** each tester gets an ID (P01, P02, ...). No names or other personal data are recorded in the results file.
- **Consent:** taking part is voluntary and a tester can stop at any time. The results are used only for the FYP report.

## 3. Set-up

- One laptop runs the dashboard locally (`streamlit run app/app.py`, see `docs/user_guide.md`), opened in Chrome or Edge.
- Before each tester, **refresh the browser page** so the dashboard starts on the Overview page with default settings.
- The facilitator gives each tester a printed task sheet (section 5, without the expected answers), a stopwatch and the questionnaire (`docs/uat_questionnaire.md`).
- One session takes about 25 to 30 minutes.

## 4. Procedure

1. **Briefing (2 min).** Explain the purpose: "We are testing the dashboard, not you." Ask testers to think aloud.
2. **Tasks (15 to 20 min).** The tester works through tasks T1 to T10 in order. The facilitator times each task and notes problems, but does not help unless the tester is stuck past the time limit.
3. **Questionnaire (5 min).** The tester fills in the questionnaire on their own.
4. **Recording.** The facilitator enters the results in a copy of `docs/uat_results_template.csv`, saved as `docs/uat_results.csv`, one row per tester.

**Recording rules:**
- `Tn_done` = `yes` only if the tester gave the expected answer **without help** and within the time limit. Otherwise `no`.
- `Tn_time_s` = seconds from reading the task to giving an answer (or to giving up).
- `comments` = the facilitator's observations, such as where the tester hesitated or what they misread.

## 5. Test tasks

The expected answers below apply to the current saved model (`models/best_model.joblib`, Random Forest, tuned) and dataset. If the model is retrained, re-check these values before running UAT. For prediction tasks, accept answers within ±2 GWh of the expected value.

| ID | Task given to the tester | Page | Time limit |
|----|--------------------------|------|-----------|
| T1 | What period does the data cover, and which model does the dashboard use for predictions? | Overview | 2 min |
| T2 | Are the generation numbers real measurements from the power station? Explain in your own words. | Any | 1 min |
| T3 | Find the rainfall trend for 2010 to 2015. What was the average rainfall per month, and which was the wettest month? | Rainfall Trends | 3 min |
| T4 | How much generation could we expect next year, from a dry year to a wet year? | Predict | 2 min |
| T5 | Over the whole period, which year had the highest total generation? | Generation Trends | 3 min |
| T6 | On the test period, which month did the best model miss by the largest amount? | Actual vs Predicted | 3 min |
| T7 | Find which model performed best, and give its RMSE. | Model Performance | 2 min |
| T8 | Predict generation for a wet month: December 2026, with rainfall Jun 150, Jul 180, Aug 200, Sep 250, Oct 400, Nov 700, Dec 900 mm. What is the prediction? | Predict | 4 min |
| T9 | Predict generation for a dry month: August 2026, with rainfall Feb 100, Mar 110, Apr 100, May 120, Jun 120, Jul 130, Aug 120 mm. Is it higher or lower than usual for August? | Predict | 4 min |
| T10 | On the Predict page, enter -50 for one month and press "Predict generation". What happens? Then fix it and get a prediction. | Predict | 2 min |

## 6. Success criteria per task

| ID | Task is successful when the tester... |
|----|----------------------------------------|
| T1 | states **Jan 1981 to Dec 2025** (540 months) and **Random Forest**. |
| T2 | says the generation data is **synthetic / simulated** (not measured), e.g. from the warning banner or sidebar note. |
| T3 | sets the period slider to Jan 2010 to Dec 2015 and reports an average of about **247 mm** per month and the wettest month **Dec 2014 (about 1,184 mm)**. |
| T4 | reads the planning range on the Predict page: about **1,566 GWh** (dry year) to about **1,981 GWh** (wet year) for 2026. |
| T5 | names **2023** (about 2,279 GWh) from the annual totals chart. |
| T6 | names **March 2022** (actual about 298 GWh, predicted about 130 GWh), from the "Largest misses" table or the chart. |
| T7 | names **Random Forest (tuned)** and an RMSE of about **36.1 GWh** (or 36.15). |
| T8 | enters all 7 values in the correct boxes and reports about **296 GWh** (near the plant maximum of about 298 GWh). |
| T9 | enters all 7 values in the correct boxes, reports about **101 GWh**, and says it is **lower than usual** (usual for August is about 112 GWh). |
| T10 | sees the error message for the negative value, corrects the value, and then gets a prediction without help. |

## 7. Overall acceptance criteria

The dashboard is accepted if all of the following hold:

| Measure | Target |
|---------|--------|
| Overall task completion rate (all testers, all tasks) | **≥ 80%** |
| Completion rate of each single task | ≥ 60% (a lower rate marks that task's page for redesign) |
| Mean questionnaire score in each category (ease of use, clarity, navigation, usefulness) | **≥ 3.5** out of 5 |
| T2 (synthetic data understood) | completed by every tester |

Run `python src/analyse_uat.py docs/uat_results.csv` to calculate these numbers. Any task or category that misses its target is listed in the report together with the planned fix.

## 8. After testing

- Group the open-ended answers and facilitator comments into themes, such as "hard to find", "unclear wording" and "wrong expectation".
- Fix problems that block a task first. Log changes in `report_notes.md`.
- If changes are large, re-test the affected tasks with 2 to 3 new testers.
