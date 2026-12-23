# How TalentMatch is evaluated

This folder holds a small benchmark, the rules for measuring with it, and the results.

The documents, the answer key and the rules on this page were written and committed **before** the software was run on them. The Git history shows this. Results are in [report.md](report.md).

## Run it yourself

```
uv run python evaluation/label.py                       # judge the pairs, saved after every answer
uv run --group evaluation python evaluation/run.py      # measure, and write the report and charts
```

`first_run.json` keeps the results of the very first run. The report compares later runs with it, because the rules were improved after their first mistakes on these documents were known.

## The benchmark

| Part | What it is | Who made it |
|---|---|---|
| `resumes/` | 20 invented resumes | Written by Sarim Hayat for this project |
| `jobs/` | 10 invented job descriptions | Written by Sarim Hayat |
| `answer_key.json` | What each document says: names, dates, jobs, degrees, skills | Written by Sarim Hayat from the texts, before the software read them |
| `labels.csv` | How well each resume fits each job, for all 200 pairs | Judged by hand by the project owner, without seeing any score |

Every person and company is invented. Resumes are turned into real files before they are read: PDFs with one or two columns, Word files, and scans that need OCR.

## Two questions

**1. Does it read documents correctly?** The software's output is compared with the answer key.

- *Text:* the share of words that were read, in the right order.
- *Details:* name, email, phone, jobs (title, company, start and end) and degrees. A detail counts only if it is right. Upper and lower case, spaces and punctuation are ignored.
- *Skills:* precision (how many of the skills it reported are in the answer key) and recall (how many skills in the answer key it reported). Different spellings of the same skill count as the same.

**2. Does it rank candidates usefully?** Each strategy ranks the 20 resumes for each job. The rankings are compared with the hand-made labels.

| Label | Meaning |
|---|---|
| 0 | Not suitable: the person does something else |
| 1 | Weak: some related skills, but key requirements are missing |
| 2 | Good: meets most requirements, worth an interview |
| 3 | Strong: meets nearly all requirements |

- *Relevant* means a label of 2 or 3.
- *Precision@K:* the share of the top K that is relevant. *Recall@K:* the share of the relevant resumes that is in the top K. *MRR:* one divided by the position of the first relevant resume. *NDCG@K:* how close the order is to the best possible order, where a label of 3 is worth more (gain 2^label − 1).
- K is 3 and 5. **NDCG@5 is the main measure.** The others are reported for completeness.
- Jobs without a relevant resume are left out of recall and MRR, and the report says how many.
- Strategies: shared words (TF-IDF), meaning (sentence embeddings), skills, experience, and the combined score with its default weights (40 skills, 35 meaning, 25 experience). A random order is the lower limit.
- When several resumes have the same score, the average over random orders of those resumes is used, so no strategy gains from luck.
- Uncertainty: 95% intervals from resampling the 10 jobs 2,000 times.
- The weights are not tuned on this benchmark. With 10 jobs that would mostly fit chance.

After the 200 pairs, 20 of them are shown again. This measures how consistent the labels are (agreement, and weighted kappa).

## Testing with real resumes

The benchmark is invented, so it cannot show how well real resumes are read. This part can, and it keeps the resumes on your own computer.

1. Collect PDF or Word files from people who clearly agreed. 20 to 30 with different layouts is a good number. Put them in `private/resumes/`. Git ignores the whole `private/` folder.
2. Enter the correct details of each one. Do this before uploading them to TalentMatch, so its answers do not influence yours:

   ```
   uv run python evaluation/real.py
   ```

3. Measure:

   ```
   uv run python evaluation/measure_real.py            # practice group, with every mistake
   uv run python evaluation/measure_real.py --final    # final group, totals only
   ```

- Every resume is put in one of two groups by chance. Mistakes in the **practice** group may be used to improve the rules. The **final** group shows only totals, so the rules cannot be adjusted to it.
- Measure the final group once, after the improvements. Only its first result is fair. Every run is kept in `private/runs.json`.
- A resume that cannot be read counts as one with every detail missing.
- Only the totals may be published. `private/mistakes.md` contains personal data.
- To remove a person, delete their file in `private/resumes/`, the file with the same name in `private/answers/`, and `private/mistakes.md`.

## Added after the rules were fixed

- The report also compares the combined score with each other strategy job by job (the difference in NDCG@5, with an interval). This was added before any pair was labelled.
- The intervals were checked with 749 random labellings. No strategy gained an advantage from the method, but with 10 jobs 11% of the 95% intervals missed the true value, where 5% would be expected. They are somewhat too narrow.
- After the first run, the rules for reading documents were improved: more headings, "to date" and seasons in dates, company endings such as S.A., cities and descriptions behind an employer, more degrees, British spellings, and about 80 more skills. The answer key was not changed.

## Limits that are known in advance

- **Sarim Hayat wrote both the documents and most of the software.** The texts were written to look like ordinary resumes, not to suit the rules, but they are cleaner and more alike than real ones. Expect worse results on real documents.
- One person labels, and is not a professional recruiter. Labels are one opinion about invented people.
- 10 jobs and 20 resumes are few. Differences between strategies are only meaningful when they are large.
- English only.
- The labels say who fits a text, not who would do the job well. Nothing here shows that the scores predict success at work.
- It is not a fairness test. Names and similar details are not used in scoring, but the benchmark is too small to look for indirect effects.
