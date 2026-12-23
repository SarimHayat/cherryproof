# Evaluation results

This page is written by `run.py`. The method, the definitions and the known limits are in [README.md](README.md). All documents are invented, so real resumes will give worse results.

## 1. Reading documents

**First run** is the fair estimate: the software had never seen these documents. Afterwards its mistakes were used to improve the rules, so the numbers under **Now** are too optimistic for new documents. They show that the improvements work, and nothing got worse.

![Share of details that were read correctly](charts/reading.svg)

| Correct | First run | Now |
| --- | --- | --- |
| Words of the text | 100% | 100% |
| Name, email and phone | 98% | 100% |
| Job titles | 79% | 95% |
| Employers | 58% | 100% |
| Job dates | 84% | 100% |
| Degrees | 73% | 91% |
| Institutions | 91% | 100% |
| Resume skills: found | 76% | 95% |
| Resume skills: right | 98% | 99% |
| Job skills: found | 85% | 96% |
| Job skills: right | 96% | 96% |
| Required or preferred | 77% | 98% |

Words read in the right order, by kind of file:

| File | Documents | Words |
| --- | --- | --- |
| PDF, one column | 11 | 100.0% |
| Word | 5 | 100.0% |
| PDF, two columns | 2 | 100.0% |
| Scan, read with OCR | 2 | 100.0% |

### Every remaining mistake

Compared without spaces, punctuation and capital letters.

<details><summary>Resume details (5)</summary>

- resume 08: Degree should be 'fullstackwebdevelopmentbootcamp', but was None
- resume 17: Job title should be 'staffnurse', but was 'staffnursesurgicalward'
- resume 17: Job title should be 'staffnurse', but was 'staffnursecareoftheelderly'
- resume 18: Degree should be 'level3diplomainadultcare', but was None
- resume 18: not in the answer key: ('level3diploma', None)

</details>

<details><summary>Resume skills that were missed (12)</summary>

- resume 02: Data Warehousing
- resume 03: Data Engineering
- resume 05: Computer Vision
- resume 06: Data Science
- resume 08: Budgeting
- resume 09: Oracle
- resume 09: REST APIs
- resume 09: Spring
- resume 12: Networking
- resume 15: Auditing
- resume 16: Budgeting
- resume 20: Machine Learning

</details>

<details><summary>Resume skills that are not in the answer key (2)</summary>

- resume 10: Unit Testing
- resume 19: Communication

</details>

<details><summary>Job details (4)</summary>

- job 02, aws: Required or preferred should be 'required', but was 'preferred'
- job 03, deep learning: Required or preferred should be 'required', but was 'preferred'
- job 04: Title should be 'frontenddeveloper', but was 'frontenddeveloperreact'
- job 09: Title should be 'registerednurse', but was 'registerednursesurgicalward'

</details>

<details><summary>Job skills that were missed (3)</summary>

- job 01: Communication
- job 01: e-commerce
- job 01: retail

</details>

<details><summary>Job skills that are not in the answer key (3)</summary>

- job 06: GitHub Actions
- job 06: Jenkins
- job 08: Accounting

</details>

## 2. Ranking candidates

**Not measured yet.** This needs a person's judgement of all 200 pairs of a job and a resume. So far 0 are labelled. No result is shown before all of them are, because knowing the outcome could influence the labels.
