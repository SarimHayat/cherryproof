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

Labels by hand: 147 × 0, 36 × 1, 7 × 2, 10 × 3. Jobs without a relevant resume: none.

### The combined score, before and after

**First run** is the fair estimate: the pairs had never been used. It showed that people with many years could pass a better match, so now the years count only as far as the skills match. That was found with these same pairs, so the numbers under **Now** are too optimistic. Only new jobs and resumes, judged by a person, can show how much of the improvement is real.

| Combined score | First run | Now |
| --- | --- | --- |
| NDCG@5 | 0.91 (0.84 to 0.98) | 0.96 (0.93 to 0.98) |
| NDCG@5, minus shared words | -0.05 (-0.10 to -0.00) | -0.01 (-0.03 to 0.03) |
| Recall@5 | 1.00 (1.00 to 1.00) | 0.97 (0.90 to 1.00) |
| MRR | 0.93 (0.80 to 1.00) | 1.00 (1.00 to 1.00) |

### All strategies

Experience stands for the years alone, whatever the skills are.

![NDCG@5 for each strategy](charts/strategies.svg)

Averages over the jobs, with 95% intervals. Higher is better.

| Strategy | NDCG@5 | NDCG@3 | Precision@3 | Precision@5 |
| --- | --- | --- | --- | --- |
| Shared words (TF-IDF) | 0.96 (0.93 to 0.98) | 0.96 (0.94 to 0.99) | 0.53 (0.43 to 0.63) | 0.34 (0.26 to 0.42) |
| Meaning | 0.96 (0.93 to 0.98) | 0.96 (0.92 to 0.99) | 0.50 (0.40 to 0.60) | 0.34 (0.26 to 0.42) |
| Combined score | 0.96 (0.93 to 0.98) | 0.97 (0.95 to 0.99) | 0.53 (0.43 to 0.63) | 0.32 (0.26 to 0.38) |
| Skills | 0.94 (0.92 to 0.97) | 0.94 (0.91 to 0.97) | 0.52 (0.42 to 0.62) | 0.32 (0.26 to 0.38) |
| Experience | 0.56 (0.41 to 0.69) | 0.48 (0.34 to 0.63) | 0.30 (0.19 to 0.40) | 0.23 (0.16 to 0.32) |
| Random order | 0.19 (0.17 to 0.22) | 0.15 (0.13 to 0.17) | 0.08 (0.06 to 0.11) | 0.08 (0.06 to 0.10) |

| Strategy | Recall@3 | Recall@5 | MRR |
| --- | --- | --- | --- |
| Shared words (TF-IDF) | 0.97 (0.90 to 1.00) | 1.00 (1.00 to 1.00) | 1.00 (1.00 to 1.00) |
| Meaning | 0.92 (0.80 to 1.00) | 1.00 (1.00 to 1.00) | 1.00 (1.00 to 1.00) |
| Combined score | 0.97 (0.90 to 1.00) | 0.97 (0.90 to 1.00) | 1.00 (1.00 to 1.00) |
| Skills | 0.94 (0.86 to 1.00) | 0.97 (0.90 to 1.00) | 1.00 (1.00 to 1.00) |
| Experience | 0.54 (0.35 to 0.73) | 0.69 (0.48 to 0.88) | 0.58 (0.43 to 0.74) |
| Random order | 0.15 (0.14 to 0.16) | 0.24 (0.23 to 0.25) | 0.24 (0.20 to 0.28) |

### Is the combined score better?

The difference in NDCG@5, job by job. When the interval includes 0, this benchmark cannot tell the two apart. With only 10 jobs the intervals are too narrow: in a check with 749 random labellings, 11% of them missed the true value instead of 5%. Read a small difference as a hint.

| Combined score compared with | Difference | Conclusion |
| --- | --- | --- |
| Shared words (TF-IDF) | -0.01 (-0.03 to 0.03) | No clear difference |
| Meaning | -0.00 (-0.03 to 0.02) | No clear difference |
| Skills | 0.01 (-0.00 to 0.03) | No clear difference |
| Experience | 0.40 (0.27 to 0.54) | Combined is better |
| Random order | 0.76 (0.72 to 0.80) | Combined is better |

### NDCG@5 for each job

| Job | Relevant resumes | Shared words (TF-IDF) | Meaning | Combined score | Skills | Experience | Random order |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 01 | 3 | 0.96 | 0.96 | 0.87 | 0.85 | 0.70 | 0.27 |
| 02 | 2 | 0.96 | 0.96 | 0.96 | 0.95 | 0.50 | 0.22 |
| 03 | 1 | 0.84 | 0.96 | 0.95 | 0.93 | 0.24 | 0.17 |
| 04 | 1 | 0.99 | 1.00 | 0.99 | 0.99 | 0.88 | 0.16 |
| 05 | 2 | 0.94 | 0.96 | 0.92 | 0.95 | 0.27 | 0.20 |
| 06 | 2 | 0.97 | 0.96 | 0.97 | 0.92 | 0.29 | 0.23 |
| 07 | 1 | 1.00 | 1.00 | 1.00 | 1.00 | 0.64 | 0.13 |
| 08 | 2 | 0.96 | 0.94 | 0.95 | 0.91 | 0.57 | 0.20 |
| 09 | 2 | 1.00 | 1.00 | 1.00 | 1.00 | 0.92 | 0.17 |
| 10 | 1 | 0.99 | 0.86 | 0.94 | 0.94 | 0.55 | 0.17 |

### Scores and labels

Each point is one resume compared with one job.

![Combined scores for each label](charts/scores-by-label.svg)

### How consistent are the labels?

20 pairs were judged twice. 19 got the same label, and 20 the same or a neighbouring one. Weighted kappa: 0.97 (1 is perfect, 0 is chance).
