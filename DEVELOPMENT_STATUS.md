# Development status

Last updated: 2026-12-26

| Phase | Status |
|---|---|
| 1. Setup and database schema | Built; CI passed on 2026-12-23 |
| 2. Backend foundation and authentication | Built; CI passed on 2026-12-23 |
| 3. Resume upload and extraction | Built; CI passed on 2026-12-23 |
| 4. Job description processing | Built; CI passed on 2026-12-23 |
| 5. Matching engine | Built; CI passed on 2026-12-23 |
| 6. Candidate management | Built; CI passed on 2026-12-23 |
| 7. Dashboard and analytics | Built; CI passed on 2026-12-23 |
| 8. Assistant | Built; CI passed on 2026-12-23 |
| 9. Evaluation and security review | Built; CI passed on 2026-12-23. Ranking measured on 2026-12-25 with 200 labels made by hand |
| 10. Docker, deployment and documentation | Built; CI passed on 2026-12-23 |

## Completed in Phase 1

- Python workspace with separate `backend` and `nlp` packages and one lock file.
- Portable PostgreSQL 18.7 with start, stop and status commands.
- 16-table schema and its first migration, tested forward, back and forward again.
- Health endpoint, checked against a real database being stopped and restarted.
- CI workflow for lint and tests.

## Completed in Phase 2

- Registration, login, session refresh, logout and "who am I" endpoints.
- Argon2id password hashing, 15-minute access tokens and sessions that end immediately on logout.
- Sign-in attempts limited after repeated failures; account events recorded in the audit log.
- A test that fails if any new endpoint is left open to signed-out visitors.
- React app: sign-in, registration, protected dashboard, not-found page, and a retry screen for when the API is down.
- TypeScript types generated from the API, with checks that they stay up to date.
- Checked in a real browser on desktop and phone sizes. Lighthouse accessibility score: 100 on the sign-in page and dashboard.

## Completed in Phase 3

- Upload of PDF and Word resumes, up to 20 at a time, with a separate result for each file. Empty, oversized, unsupported, damaged, password-protected and duplicate files are refused or reported with a reason.
- Private file storage under random names. Only the recruiter who uploaded a file can download it, and deleting a candidate deletes the file.
- Text extraction with column detection, tables and page headers. Scanned PDFs are read with Tesseract OCR.
- A background worker that reads each file in a separate process with a time limit, and picks up interrupted files after a restart.
- Extraction of contact details, jobs, dates, education and skills. Each detail keeps the line it came from and a confidence level. Missing details stay empty.
- Total experience that counts overlapping jobs once and is marked "About" when dates give only a year.
- Screens for uploading, the candidate list, the profile, editing and deleting.
- 265 automated tests in the project: 125 backend, 30 frontend and 110 NLP.
- Checked in a real browser on desktop and phone sizes with the four sample resumes, including the scan. Lighthouse accessibility score: 100 on the candidate list and profile.

## Completed in Phase 4

- Extraction of the job title, required and preferred skills, experience, education, responsibilities and other requirements from pasted job descriptions. Each one keeps the sentence it came from and a confidence level.
- Alternatives such as "React or Angular" are one requirement that either skill meets. Migration 0003 adds this and carries existing data over in both directions.
- Lines about personal characteristics are left out and shown to the recruiter. The API also refuses them when typed in by hand.
- Requirements the rules do not understand are kept under "Technical and other requirements" instead of being dropped.
- Screens for the job list, adding a job, checking and editing requirements, editing the description, opening, closing and deleting. The dashboard shows recent jobs and candidates.
- Changing a description marks the requirements as possibly out of date. They are replaced only when the recruiter confirms it.
- 452 automated tests in the project: 155 backend, 46 frontend and 251 NLP.
- Checked in a real browser on desktop and phone sizes. Lighthouse accessibility score: 100 on the job page and the requirements editor.

## Completed in Phase 5

- A matching engine in plain Python that runs without the web app, a database or a paid AI service. It compares skills, meaning, relevant experience and shared words.
- Experience counts only the time in relevant jobs, gives a reason for each job, and counts overlapping months once.
- Every score can be traced: score, weight and points for each part, the resume line behind each skill, and what was not found.
- A confidence level with its reasons, based on how much information there was.
- Scoring weights that each recruiter can change. They must add up to 100%.
- Only new or changed candidates are scored again. Outdated scores are marked.
- Names, contact details, location, employers, schools and education dates are left out. A test changes them all and expects exactly the same score.
- Cached language model vectors belong to a job or candidate and are deleted with it (migration 0004).
- Screens for the ranking, the explanation of one score and the weights.
- Measured on the development machine: 204 candidates scored in 9 seconds with two runs and an edit at the same time, and in about 1 second when only the calculation is repeated.
- 536 automated tests in the project: 181 backend, 62 frontend and 293 NLP.
- Checked in a real browser on desktop and phone sizes. Lighthouse accessibility score: 100 on the ranking and the explanation.

## Completed in Phase 6

- Search over names, job titles, companies, places and skills. Filters for skills, experience and applicants of one job. The filters are kept in the page address, so "back" and bookmarks work.
- When filtering by experience, the app says how many candidates were left out because their experience is unknown.
- Recording who applied for a job and when, for one candidate or many at once. The ranking can show only applicants.
- A history on each profile: jobs applied for, the newest score and all earlier scores, each with its explanation.
- Comparison of two to four candidates against one job, row by row, with an option to show only what differs. It needs up-to-date scores, so everyone is measured with the same requirements and weights.
- A resume preview: a picture of each PDF page next to the text that was read. Pages are drawn in a separate process with a time limit, and nothing inside the file runs in the browser.
- Measured on the development machine with 3,000 candidates: 0.1 to 0.3 seconds for search and skill filters, 0.8 seconds for the experience filter.
- 585 automated tests in the project: 204 backend, 82 frontend and 299 NLP.
- Checked in a real browser on desktop and phone sizes. Lighthouse accessibility score: 100 on the candidate list and the comparison.

## Completed in Phase 7

- An analytics page: applications over time, years of experience, most common skills, applicants per job, required skill coverage and the spread of matching scores. The last two can be narrowed to one job.
- Every number is counted from the recruiter's own records when the page opens. A chart without data says what is missing instead of showing zeros or examples.
- Each chart can be switched to a table with the same numbers. Bars for skills, experience and jobs open the candidates behind them.
- The chart library is loaded only when a chart is needed.
- A menu button on phones, and an error screen with a way back if a page breaks.
- 610 automated tests in the project: 218 backend, 93 frontend and 299 NLP.
- Checked in a real browser on desktop and phone sizes, with 44 invented candidates and with an empty account. Lighthouse accessibility score: 100 on the analytics page.

## Completed in Phase 8

- An assistant that answers questions such as "Find candidates with Python and SQL", "Compare candidates for a job" and "Explain Priya's score". It understands follow-up questions such as "Which of them know SQL?".
- Every answer is built from the recruiter's own records, links to them, and quotes the resume line behind each skill. No sentence is written by a language model.
- When a name or job is unclear, it asks which one is meant. Words it did not use are shown.
- It refuses questions about personal characteristics, does not list people who seem to lack a skill, and cannot change or delete anything.
- An optional model in Ollama helps with questions the rules do not understand. It receives only the question, never candidate data, and only chooses what to look up. Everything works without it. Tried with `llama3.2:3b` on the development machine: 2 to 12 seconds for those questions, against less than half a second for the rules.
- Questions and answers are not stored. The conversation is kept in the page until it is reloaded or the recruiter signs out.
- 758 automated tests in the project: 266 backend, 102 frontend and 390 NLP.
- Checked in a real browser on desktop and phone sizes. Lighthouse accessibility score: 100 on the assistant page.

## Completed in Phase 9

- A benchmark of 20 invented resumes and 10 invented jobs with an answer key. The documents, the key and the measuring rules were committed before the software was run on them.
- Document reading was measured. On the first run it read 100% of the words, 79% of job titles, 58% of employers and 76% of resume skills correctly, and 3 of 10 jobs had their required skills marked as preferred. After the rules were improved, the same documents give 100%, 100% and 95%. The second set of numbers is too optimistic for new documents. See the [report](evaluation/report.md).
- Ranking measures (Precision@K, Recall@K, MRR, NDCG@K) with 95% intervals, a comparison of five strategies with a random order, and charts. They were tested on cases calculated by hand, and with 749 random labellings to check that no strategy gains from the method.
- A page for labelling the 200 pairs, without names, contact details or scores. Every answer is saved at once.
- Ranking was measured after the project owner had judged all 200 pairs. NDCG@5: shared words 0.96, meaning 0.96, skills 0.94, combined score 0.91, experience 0.56, random order 0.19. The combined score had every suitable person in the top five for all 10 jobs, but did not beat simple word matching. Of 20 pairs judged twice, 19 got the same label. See the [report](evaluation/report.md).
- A [security review](docs/security.md) with six problems fixed.
- A settings page: change your name or password, and delete the account with all its data.
- 833 automated tests in the project: 277 backend, 105 frontend and 451 NLP.
- Checked in a real browser on desktop and phone sizes. Lighthouse accessibility score: 100 on the settings page.

## Completed in Phase 10

- Docker images for the API and the web server, and a Compose setup that starts everything with one command. The language model and the OCR file are included, so the running app needs no internet.
- A second Compose file for a public server, with automatic HTTPS.
- A web server that sends security headers, and passes on the visitor's real address so sign-in limits work for each visitor.
- A test in GitHub Actions that builds everything, uses the running app like a recruiter, makes a backup, deletes everything, restores the backup and checks the data.
- A [deployment guide](docs/deployment.md), a final README with pictures, and a [guide to how the app works](docs/how-it-works.md).
- Monthly update proposals for all libraries (Dependabot).
- Checkboxes that match the rest of the design.
- spaCy and pandas removed: they were installed but never used.
- 832 automated tests in the project: 277 backend, 105 frontend and 450 NLP.

## Added after Phase 10

- A form for entering the correct details of real resumes, and a script that measures how well they are read. The resumes stay in a folder that Git ignores, and half of them are kept for a fair final test. No resumes have been measured with the form yet.
- Reading measured on 600 real, public resumes: 300 for improving the rules, 300 for a fair test. In the fair test, job titles went from 75% to 90%, employers from 33% to 90%, degrees from 68% to 76% and schools from 64% to 83%. The employers' names were filled in, because the source had removed them. See [the method and its limits](evaluation/README.md#measuring-with-public-resumes).
- Better reading rules: dates between title and employer, titles with a comma, cities behind employers and schools, more job words, degrees and headings, jobs with only a start date.
- `Start Cherryproof.bat` starts the whole app on Windows with a double-click and opens the browser. Tested by hand: normal start and stop, opening it twice, a busy port, a missing installation, and closing the window with the X. There is no automated test for it.
- The project is now called Cherryproof. It was TalentMatch first, and then Symbolon for a day. The settings, the Docker names and the sign-in cookie were renamed too, so everyone has to sign in once more. Settings that start with `SYMBOLON_` must be renamed to `CHERRYPROOF_` in `.env`.
- A new design for every page: white sheets on a soft green ground, a deep green side panel, the ranking on the left and the chosen person's evidence on the right. Looked at in a browser at laptop, tablet and phone width with invented people. Lighthouse gave the Matches page 100 for accessibility.
- A picture of where everyone stands between 0 and 100% for a job, on the Ranking page and on the dashboard. The dashboard starts with the open jobs and how many people still wait for a decision.
- Dark mode: Light, Dark or Same as my device, in the side panel and under Settings. The choice is remembered in that browser, and new visitors get what their device uses. All pages were checked in a browser at laptop and phone width, with text contrast of at least 4.5 to 1. Lighthouse gave the settings page in dark 100 for accessibility.
- Shortlist, Maybe and No for each candidate of a job, with tabs and search on the Ranking page (migration 0005). Decisions never change a score.
- Faster reviewing: Previous and Next beside the chosen person, also after a decision took them off the list. The Jobs page shows how many people of each job wait for a decision, with a button that starts there.
- Calmer pages: a resume line that proves several details is shown once in a profile, lists keep their shape while they load, and large screens are used up to 1792 pixels of content.
- New sign-in and create-account pages on one screen: every field is broken in two, and its halves slide together once it is filled in. The password can be shown while typing. Looked at in a browser from 320 to 1920 pixels wide, in light, dark and high contrast, with empty, filled, refused and incomplete forms.
- A new logo for the new name: one cherry whose stem and leaf are a check mark. Picked, and proven.
- The sign-in form is smaller, its edges line up, and it was checked again from 320 to 1920 pixels wide.
- A small language model, trained for this project on a laptop, marks job titles, employers, degrees and schools. In a fair test on 300 public resumes it was better than the rules: job titles 93% against 91%, employers 95% against 92%, degrees 87% against 78%, schools 93% against 82%. See [the method and its limits](evaluation/README.md#a-model-trained-for-this-project). Tried in the running app with an invented PDF, Word file and scan.
- Another new design for every page, which replaces the side panel: one white window with a menu along its top, cards with thin lines, olive green, striped bars and a half-circle for a score. The font is Plus Jakarta Sans. The dashboard shows totals, how well everyone fits the job you pick, how far its review is and who is next. All figures come from the database. All 18 pages were looked at in a browser at 390, 768, 1024, 1440 and 1920 pixels wide, and in dark at 390 and 1440: text contrast is at least 4.5 to 1 and nothing is wider than the screen. Lighthouse gave the dashboard 100 for accessibility.
- The sign-in and create-account pages show the whole window broken in two, like their fields: green with the project's one-line promise, and paper with the form. The gap closes while the form is being sent. Looked at in a browser from 320 to 1920 pixels wide, in a window 560 pixels high, and with empty, filled, refused and sending forms, in light and dark.
- A hiring board for each job (migration 0006): everyone on the shortlist in five stages, with notes, an interview date, contact details and a history of every move. Cards can be dragged, and everything also works with buttons and the keyboard. Used in a browser with invented people: a card dragged with the mouse, a person opened, noted and closed with the keyboard. Looked at from 390 to 1440 pixels wide, in light and dark. Lighthouse gave the board 100 for accessibility.
- A Share shortlist button on the hiring board: a PDF or an Excel file for the hiring manager, with each person's stage, interview time, fit, and required skills found and not found. Contact details and notes are left out unless they are ticked. The PDF is made in a helper process with a time limit. Text from resumes is always written as plain text, never as a formula, a link or markup.
- Job titles, employers and schools no longer keep the comma or dash that separated them from the next word in the resume.
- Ready-made messages on the hiring board (migration 0007): a first contact, interview invitation, offer or rejection with the details filled in. It opens in the recruiter's own email or WhatsApp, or is copied, and the app itself never sends anything. Afterwards it asks whether the message was sent, writes a note and can move the person on. Each recruiter can change the texts in Settings. Clicked through in a browser with invented people, and looked at from 320 to 1440 pixels wide, in light and dark. The links were checked by their content; no real email or WhatsApp message was opened.
- Notes, job descriptions and messages accept text pasted from websites and documents with hard spaces, joined emoji, and Persian or Arabic letters. These were refused before.
- When a resume has the job title and employer on one line, such as "Statistician, National Survey Office", the employer no longer stays in the title. On the two groups of public resumes used for practice, 8 more job titles and 2 more employers were right, and no kind of detail got worse. That is not a fair test, because rules were improved on these resumes. Resumes read before this change keep their details until they are read again.
- The dashboard starts with what needs attention on the hiring boards of all jobs: interviews in the next seven days, and people to follow up with because the interview is over or nothing happened for more than five days. A name opens that person on their board. Looked at in a browser with invented people from 320 to 1440 pixels wide, in light and dark.
- A polish of every page, without a new look: the menu shows where you are on a score or comparison, the list of people for a job is called the ranking everywhere, rows of tabs fade out where more follow, titles have one size, lists to choose from have their own arrow, bullets in job descriptions line up, and "Page not found" is easier to read. Looked at in a browser at 1440 and 390 pixels wide in light and dark, the changed pages also at 1024 and 768 and in high contrast, with invented people.
- Fixes after a review of how it works in daily use. Reviewing: the name and the decision stay in view, keys decide and go to the next person, ticked people get one decision together, a degree the job asks for is shown, and a finished review leads to the hiring board. Not losing work: pages ask before unsaved changes are left, leaving the hiring board can be undone, a double click moves someone only one stage, and the delete questions say everything that goes. Finding the way: Job, Ranking and Hiring are next to every job title, a profile shows the person's stage, forms have the original text beside them, and the assistant says that it cannot see the hiring board. A "Check this" mark explains itself and can be confirmed as right. Changes are announced to screen readers. Tried in Chrome with a real mouse, keyboard and phone-sized touch screen, with invented people, and looked at from 390 to 1440 pixels wide, partly in dark.
- More fits on a laptop: in a window at least 1024 pixels wide and lower than 800, every page has thinner edges, lower rows and one low row of number boxes. The text keeps its size, except the hint in the ranking's search box, the numbers in those boxes and the percentage in the half-circle. The ranking is then exactly as high as the window: the menu, the tabs, the search and the chosen person stay in place and only the list scrolls. At 1536 by 700 pixels, a common laptop at 125%, it shows six people instead of two. Lower than 576 pixels, the page scrolls as a whole again. Measured in Chrome with invented people, from 1024 to 1536 pixels wide and 466 to 789 high, partly in dark. Higher windows and phones look the same as before.
- The Assistant page has a new layout. It starts with "What do you want to know?", the question field and four questions made from the recruiter's own skills and jobs. After that it is a chat: the field stays at the bottom, answers are low rows with a bar where there is a percentage, and up to three questions that fit the last answer are ready to press. The top menu has a button for light and dark next to the search (on a phone it is in the opened menu), and Settings moved into the account menu. Every suggested question was pressed in Chrome with invented people and got an answer. Looked at from 390 to 1536 pixels wide, in light and dark.
- A new dark mode, chosen from pictures next to light mode: the same leaf green, marigold and slanted stripes on a warm, nearly black page, with a green light behind the menu and cards that are lighter than the page instead of outlined. The green is brighter for words, bars and the logo than for buttons, so that everything can be read. Light mode was compared picture by picture before and after on 21 pages, at 1440 and 390 pixels wide, and is exactly the same. In the dark, those pages were looked at in both widths, with a menu, a panel and a dialog open. The contrast check found no text under 4.5 to 1. People who ask their device for more contrast get stronger edges.
- Less on each page, chosen from pictures before and after: things that were said twice are gone. The dashboard no longer repeats two charts from the analytics page or the person with the highest score, and is 45% shorter at 1536 by 700 pixels. The job, profile and analytics pages lost their rows of number boxes. Resume and job lines stand under a detail only while it still has to be checked, and always under skills. Shared words are hidden while they count for nothing, long lists of meanings are folded, and closing or deleting a job is in a small menu. The built pages were compared with the chosen pictures pixel by pixel, and looked at in Chrome with invented people at 390 and 1440 pixels wide, partly in dark.
- Six small moments, chosen from a page where they could be tried, that answer something that really happened. The last decision of a review shows the cherry, the counts and the people on the shortlist. Shortlist draws the check mark of the logo. An upload of several files counts how many are read. Someone who is hired gets a gold edge and the days since the shortlist. The half-circle on the score page fills up. Empty pages have a drawing and one button. All of them stay still for people who turned animations off. The person you decide about on the To review list now stays open; before, the next person could take their place at once. Used in a browser with invented people at laptop width in light and phone width in dark.
- Version 1.1: years of experience count only as far as the skills match, and the score page says so in numbers. The first ranking test had shown that long careers could pass better matches. On the same 200 pairs, NDCG@5 went from 0.91 to 0.96, level with shared words, and a suitable person now comes first for all 10 jobs instead of 9. One suitable person fell out of a top five. This is not a fair test, because the cause was found with these pairs. Scores from before are marked as out of date until they are calculated again, and can still be opened.
- 1,286 automated tests in the project: 373 backend, 226 frontend and 687 NLP.

## Outstanding

- **The ranking needs a new fair test.** The experience part was changed after the first test, using what that test showed. About 30 new jobs, judged by hand, would show how much of the improvement is real.
- The Docker setup has only run in GitHub Actions. Getting an HTTPS certificate for a real domain has not been tried.
- There is no password reset or email verification. Both need an email service.

## Known limitations

- Failed sign-in counts are kept in memory: they reset when the API restarts and are not shared between several API processes.
- Registration reveals whether an email already has an account. It is limited to 20 attempts per hour from one address. Fixing it completely needs email verification.
- With a different web server than the included one, the API must be told to trust it, or all visitors will share one address for sign-in limits.
- The database does not check that a job and candidate in one match belong to the same recruiter. The matching service only ever loads the recruiter's own, and tests cover this.
- **Matching was only measured on a small, invented benchmark:** 10 jobs, 20 resumes and one person's judgement, with reading rules that had been improved on the same documents. The combined score did not rank better than simple word matching there: slightly worse in the first run, and level after a fix found with the same pairs.
- The default weights, the 75/25 split between required and preferred skills, and the similarity limits for relevant experience are starting points without scientific support.
- Similarity between job titles is imperfect. "Data Analyst" is close to "Data Scientist", but "BI Developer" is not recognised as related. The reason for each decision is shown so the recruiter can disagree.
- Unrelated texts still get a similarity of about 10 to 30%, so an unrelated resume scores around 10% and not zero.
- "Not found in the resume" means the rules did not find the skill. The person may still have it. For example, SQL Server or PostgreSQL does not yet count as knowing SQL.
- Education requirements only affect the Meaning part. The ranking shows the degrees in the resume next to them, but the recruiter has to judge whether they fit.
- Names and similar details are left out of scoring, but hints can remain in free text, such as a language someone speaks.
- "Match candidates" always scores every candidate, not only those who applied. The ranking can be narrowed to applicants afterwards.
- Applications are recorded by the recruiter. There is no page where candidates apply themselves.
- Search finds words exactly as written. It does not correct spelling mistakes.
- Skill coverage and the spread of scores use the newest saved score for each candidate and job, including outdated ones. The page says how many are outdated.
- "Most common skills" and "Applicants per job" show the first ten. The number of jobs left out is shown.
- The assistant understands English questions of the kinds it knows. With other questions it says so, or uses the optional language model, which can misread a question. The answer always shows what was looked up.
- "5 years of Python" counts all work experience, not only the years with Python. The assistant says so.
- Lists for choosing a job show the newest 100 jobs.
- Word files are previewed as text only.
- **Real layouts, names and contact details have not been measured.** The public resumes were rebuilt from web pages of one website that had removed names. Even there, about one in fifteen job titles and one in eight degrees is misread or missed with the trained model, and more with only the rules. The recruiter's review is a necessary step, not a formality.
- The trained reading model is only on the computer where it was trained. Docker, GitHub Actions and new installations use the rules, unless its folder is copied there.
- The trained model sometimes marks a school as a degree, for example "Harbour Sixth Form". It was unsure there, so the app showed "Check this".
- Job descriptions are English only and must be pasted as text. Files cannot be uploaded.
- Descriptions written as paragraphs without headings give less certain results than ones with a requirements section.
- The rules for personal characteristics cannot catch every wording, so the recruiter should still read the requirements.
- Editing the wording of a responsibility removes the quoted sentence it came from.
- Only skills in the built-in dictionary (`nlp/cherryproof_nlp/data/skills.json`) are found automatically. Others can be added by hand.
- "R", "C" and "Go" are only recognised inside a skills list, because they are also ordinary letters and words.
- With dates such as "Summer 2023" only the year is used, so the length of that job stays unknown.
- Resumes that were already read keep the details found then. To use the improved rules and the trained model, delete the candidate and upload the resume again.
- OCR is English only, and can misread letters. In the sample scan it reads `daniel.osei` as `daniel.ocsei`, so contact details from scans are always marked "Check this".
- Word files that contain only pictures are not read with OCR.
- The background worker assumes one API process. Running several needs a different way to recover interrupted files.
- Download managers such as Internet Download Manager take over PDF downloads in the browser. The app detects this and says so.
- `uvicorn --reload` can stop at "Reloading..." on Windows. This also happens with an empty app, so it is not caused by Cherryproof.
- NLP tests are slow the first time after installation because large libraries load from disk.

## Known bugs

None known.
