# Evaluation results

This page is written by `run.py`. The method, the definitions and the known limits are in [README.md](README.md). All documents are invented, so real resumes will give worse results.

## 1. Reading documents

![Share of details that were read correctly](charts/reading.svg)

| Correct | Share |
| --- | --- |
| Words of the text | 100% |
| Name, email and phone | 98% |
| Job titles | 79% |
| Employers | 58% |
| Job dates | 84% |
| Degrees | 73% |
| Institutions | 91% |
| Resume skills: found | 76% |
| Resume skills: right | 98% |
| Job skills: found | 85% |
| Job skills: right | 96% |
| Required or preferred | 77% |

Words read in the right order, by kind of file:

| File | Documents | Words |
| --- | --- | --- |
| PDF, one column | 11 | 100.0% |
| Word | 5 | 100.0% |
| PDF, two columns | 2 | 100.0% |
| Scan, read with OCR | 2 | 100.0% |

### Every remaining mistake

Compared without spaces, punctuation and capital letters.

<details><summary>Resume details (46)</summary>

- resume 01: Company should be 'bramblerye', but was 'brambleryeonlineclothing'
- resume 05: Name should be 'inescarvalho', but was 'drinescarvalho'
- resume 05: Job title should be 'postdoctoralresearcher', but was None
- resume 05: Company should be 'instituteforbiomedicalimaging', but was None
- resume 05: Start should be '2022-10', but was None
- resume 05: End should be 'present', but was None
- resume 05: Job title should be 'machinelearningengineer', but was None
- resume 05: Company should be 'vistolabs', but was None
- resume 05: Start should be '2018-02', but was None
- resume 05: End should be '2018-09', but was None
- resume 06: Company should be 'peachtreeinsurance', but was 'peachtreeinsuranceatlanta'
- resume 07: Company should be 'voltahealth', but was 'voltahealthmilan'
- resume 07: Company should be 'studiopennello', but was 'studiopennellomilan'
- resume 07: Institution should be 'politecnicodimilano', but was None
- resume 08: Degree should be 'fullstackwebdevelopmentbootcamp', but was None
- resume 09: Job title should be 'seniorsoftwareengineer', but was None
- resume 09: Company should be 'polpaysa', but was None
- resume 12: Job title should be 'itsupportengineer', but was None
- resume 12: Company should be 'caldervalleycouncil', but was None
- resume 12: Start should be '2019-06', but was None
- resume 12: End should be 'present', but was None
- resume 12: Degree should be 'highernationaldiploma', but was 'diploma'
- resume 13: Company should be 'tessellate', but was 'tessellatesoftwareforschools'
- resume 14: Job title should be 'projectmanager', but was None
- resume 14: Company should be 'deltamarineengineering', but was None
- resume 14: Start should be '2016', but was None
- resume 14: End should be '2024', but was None
- resume 14: Job title should be 'siteengineer', but was None
- resume 14: Company should be 'deltamarineengineering', but was None
- resume 14: Start should be '2009', but was None
- resume 14: End should be '2016', but was None
- resume 15: Degree should be 'bachelorofaccountancy', but was 'bachelor'
- resume 16: Job title should be 'financeintern', but was None
- resume 16: Company should be 'bayfrontcreditunion', but was None
- resume 16: Start should be '2026', but was None
- resume 16: End should be '2026', but was None
- resume 16: Degree should be 'bba', but was 'ba'
- resume 17: Company should be 'stcolumbashospital', but was 'surgicalward'
- resume 17: Company should be 'rosewoodnursinghome', but was 'careoftheelderly'
- resume 18: Job title should be 'careworker', but was None
- resume 18: Company should be 'homesteadcare', but was 'careworkerhomesteadcare'
- resume 18: Degree should be 'level3diplomainadultcare', but was None
- resume 18: not in the answer key: ('diploma', None)
- resume 19: Company should be 'outbacksupplyco', but was 'outbacksupplycoonlinestore'
- resume 19: Degree should be 'bachelorofcommunication', but was 'bachelor'
- resume 20: Institution should be None, but was 'highschooldiploma'

</details>

<details><summary>Resume skills that were missed (54)</summary>

- resume 02: Business Intelligence
- resume 02: Data Modelling
- resume 02: Data Warehousing
- resume 02: DAX
- resume 02: Power Query
- resume 02: SSIS
- resume 03: Data Engineering
- resume 04: Data Engineering
- resume 05: Computer Vision
- resume 05: LaTeX
- resume 05: OpenCV
- resume 06: Data Science
- resume 06: MLflow
- resume 07: Accessibility
- resume 08: Budgeting
- resume 09: gRPC
- resume 09: Hibernate
- resume 09: Oracle
- resume 09: REST APIs
- resume 09: Spring
- resume 10: Maven
- resume 10: Mockito
- resume 11: Grafana
- resume 11: Helm
- resume 11: Prometheus
- resume 12: Active Directory
- resume 12: Networking
- resume 12: Windows Server
- resume 13: Miro
- resume 13: Roadmapping
- resume 14: Contract Negotiation
- resume 14: MS Project
- resume 14: Primavera P6
- resume 14: PRINCE2
- resume 15: Auditing
- resume 15: Financial Modelling
- resume 15: IFRS
- resume 15: Variance Analysis
- resume 16: Bloomberg Terminal
- resume 16: Budgeting
- resume 16: PowerPoint
- resume 17: IV Therapy
- resume 17: Medication Administration
- resume 17: Wound Care
- resume 18: Basic Life Support
- resume 18: Infection Control
- resume 18: Manual Handling
- resume 19: Copywriting
- resume 19: Email Marketing
- resume 19: Google Ads
- resume 19: Mailchimp
- resume 19: WordPress
- resume 20: Google Ads
- resume 20: Machine Learning

</details>

<details><summary>Resume skills that are not in the answer key (3)</summary>

- resume 10: Unit Testing
- resume 14: Negotiation
- resume 19: Communication

</details>

<details><summary>Job details (20)</summary>

- job 02, aws: Required or preferred should be 'required', but was 'preferred'
- job 03, deep learning: Required or preferred should be 'required', but was 'preferred'
- job 04: Title should be 'frontenddeveloper', but was 'frontenddeveloperreact'
- job 06: Years asked for should be {3.0}, but was set()
- job 06, ansible: Required or preferred should be 'required', but was 'preferred'
- job 06, aws: Required or preferred should be 'required', but was 'preferred'
- job 06, ci/cd: Required or preferred should be 'required', but was 'preferred'
- job 06, docker: Required or preferred should be 'required', but was 'preferred'
- job 06, google cloud: Required or preferred should be 'required', but was 'preferred'
- job 06, kubernetes: Required or preferred should be 'required', but was 'preferred'
- job 06, linux: Required or preferred should be 'required', but was 'preferred'
- job 06, terraform: Required or preferred should be 'required', but was 'preferred'
- job 09: Title should be 'registerednurse', but was 'registerednursesurgicalward'
- job 09, communication: Required or preferred should be 'required', but was 'preferred'
- job 09, patient care: Required or preferred should be 'required', but was 'preferred'
- job 09, teamwork: Required or preferred should be 'required', but was 'preferred'
- job 10: Years asked for should be {2.0}, but was set()
- job 10, content marketing: Required or preferred should be 'required', but was 'preferred'
- job 10, google analytics: Required or preferred should be 'required', but was 'preferred'
- job 10, seo: Required or preferred should be 'required', but was 'preferred'

</details>

<details><summary>Job skills that were missed (13)</summary>

- job 01: Communication
- job 01: e-commerce
- job 01: retail
- job 02: data engineering
- job 03: mlops
- job 04: accessibility
- job 06: grafana
- job 06: prometheus
- job 08: financial modelling
- job 09: medication administration
- job 10: copywriting
- job 10: email marketing
- job 10: google ads

</details>

<details><summary>Job skills that are not in the answer key (3)</summary>

- job 06: GitHub Actions
- job 06: Jenkins
- job 08: Accounting

</details>

## 2. Ranking candidates

**Not measured yet.** This needs a person's judgement of all 200 pairs of a job and a resume. So far 0 are labelled. No result is shown before all of them are, because knowing the outcome could influence the labels.
