# How Cherryproof works

How scores are calculated is in the [README](../README.md#how-matching-works).

## Signing in

1. Passwords are hashed with Argon2id. The original is never stored.
2. Signing in returns a 15-minute access token, which the page keeps in memory only, and a session cookie that page scripts cannot read.
3. When the access token expires, the page uses the cookie to get another one.
4. Every request checks that the session is still active, so signing out takes effect immediately.
5. After 10 failed attempts on one account from one address, sign-in is blocked for up to 15 minutes.
6. Changing the password in Settings signs out all other devices. Deleting the account removes every job, candidate, score and file.

## Reading resumes

1. An upload is checked by its content, not its name. Exact duplicates, empty, oversized and unsupported files are refused with a reason.
2. The file is stored under a random name in a private folder. It can only be downloaded through the API by the recruiter who uploaded it.
3. A background worker reads it in a separate process with a time limit, so a damaged or hostile file cannot stop the app.
4. Pages without text go through OCR.
5. Rules find contact details, jobs, dates, education and skills. A small model trained for this project then marks the job title and employer in each job, and the degrees and schools. Without the model's files, the rules do this too. Each detail is saved with the line it came from and a confidence level. When the model is unsure, the detail is marked "Check this". Anything not found stays empty.
6. The recruiter can correct every detail. Corrections are marked as edited, and the original evidence is kept.

Resume text is only ever treated as data. The model runs on your own computer. It can only point at words that are in the resume, and cannot write any or follow instructions.

## Reading job descriptions

1. The recruiter pastes the description. Rules find the job title, skills, experience, education, responsibilities and other requirements, and keep the sentence each one came from.
2. A skill is *required* only when the description asks for it. A skill that is only mentioned, for example in the duties, is listed as *preferred* and marked "Check this". Press the mark to see the sentence, and say that it is right or correct it.
3. "React or Angular" is kept as one requirement that either skill meets.
4. Lines about personal characteristics such as age, gender or nationality are left out, and the recruiter is told which ones.
5. Every job starts as a draft. The recruiter corrects the requirements, with the description next to the form, then opens the job for matching.
6. Changing the description later never changes the requirements silently. The app says they may be out of date and offers to read them again.

## Deciding who to talk to

- In a job's **Ranking**, choose a person to see their evidence, then press **Shortlist**, **Maybe** or **No**. Press the same button again to take the decision back.
- With a keyboard, press **S**, **M** or **N** to decide, and the arrow keys for the previous or next person. The keys never take a decision back, and they can be turned off under the buttons.
- To decide about several people at once, tick them in the list and choose one of the three.
- A degree that the job asks for is shown next to the degrees in the resume. Cherryproof does not judge it: a degree has no part of its own in the score.
- The strip above the list shows where everyone stands between 0 and 100%, so you can see whether somebody is far ahead or many are close together. A filled green circle is on the shortlist, a yellow one is a Maybe, and an empty one is a No. Click a circle to open that person.
- The tabs show everyone, the people still to review, and each of the three groups.
- A decision belongs to one job. The same person can be on the shortlist for one job and a "No" for another.
- Decisions never change a score, and they stay when scores are calculated again. The app never decides by itself, and "No" does not delete or hide anyone.

## From the shortlist to the first day

- Next to a job's title, switch between **Job**, **Ranking** and **Hiring**. **Hiring** is the hiring board. Everyone on the shortlist is there, in the column of their stage: Shortlisted, Contacted, Interview, Offer or Hired.
- Drag a card to another column, or open a person and press **Move to**. On a phone or a small screen, one column shows at a time, and you move people with the buttons.
- Opening a person shows their email address, phone number, resume, interview date, your notes and every move so far. **Message** has a text ready (see below) and **Call** opens your own phone program.
- A card says "Waiting" when nothing was noted or moved for more than five days. An interview that is over is marked too, so that you decide what comes next.
- The dashboard brings this together for all your jobs. **Interviews** lists those of the next seven days. **Time to follow up** lists interviews that are over, and people for whom nothing happened for more than five days. Click a name to open that person on the board. When nobody needs attention, the lists are not there.
- A note, a move or a new interview date takes someone off **Time to follow up**. So does closing the job, but its interviews that are still to come stay on the list.
- **Not selected** takes someone off the board. Nothing is deleted, and they can be put back where they were.
- Stages and notes belong to one job. If you take someone off the shortlist, they leave the board. The app says so and offers **Undo**, and their stage and notes are kept for when they return. Deleting the candidate or the job deletes them.
- Only you move people. Stages and notes never change a score.

## Writing to someone

- Open a person on the hiring board and press **Message**. There is a text for a first contact, an interview, an offer and a rejection. The one that fits their stage is chosen, and you can pick another.
- Their name, the job, the interview time and your name are filled in. Without an interview date, or when it has passed, the invitation asks which days are possible. Whatever Cherryproof cannot fill in stays between brackets, with a warning.
- **Open in email** and **WhatsApp** open your own programs with the text in them. **Copy** is for any other way. Cherryproof never sends anything: you read it once more and press send.
- WhatsApp needs a phone number with its country code, such as +92. Cherryproof does not guess the country. You can correct the number in the candidate's details.
- A very long text does not fit in a link to an email program. It is then copied, so that you can paste it.
- Afterwards Cherryproof asks whether you sent it, because it cannot see that. A yes writes a note on the board, and moves the person to the next stage if you want.
- Under **Settings**, **Change your messages** changes each text for good. The original can always be put back.
- With WhatsApp, the phone number and the text go to WhatsApp as soon as you press its button. Nothing goes there before that.

## Sharing a shortlist

- On the hiring board, **Share shortlist** makes a file for the hiring manager. A PDF is easy to read and print. An Excel file can be sorted and has an empty column for comments.
- Each person has their name, current job, stage, interview time, fit, and the required skills that are and are not in their resume. The best fit comes first.
- "Not in the resume" does not mean that someone lacks a skill. They may not have written it down.
- Email addresses, phone numbers and your notes are left out unless you tick them, every time you make a file. People you did not select are never in it.
- Interview times are in the time zone of your device.
- Cherryproof only makes the file. You decide who gets it, and changes on the board do not reach a file that was already made.

## Comparing candidates

- Tick two to four candidates, choose **Compare**, and pick a job. Each row is one thing the job asks for, with the resume line that shows it.
- Only up-to-date scores are compared. If one is missing or out of date, the app asks you to update it first, so nobody is measured with older requirements or weights.
- Schools are left out of the comparison, as they are in matching.
- To record who applied, tick people under **Candidates** and choose **Add to a job**. This does not change any score.

## Analytics

- Everything on the Analytics page is counted from your own jobs, candidates, applications and saved scores. If there is nothing to count, the page says so.
- Skill coverage is the share of scored candidates whose resume shows a required skill. "Not found" means the app did not find it, not that nobody has it.
- Candidates without usable job dates are left out of the experience chart, and the page says how many.
- Every chart has a table view with the same numbers.

## The assistant

1. Rules turn the question into a lookup: what is asked, which skills, how many years, which people and which job.
2. The database answers it. The reply is put together from those records, with links and the resume lines behind them.
3. If the rules do not understand the question and you have set `CHERRYPROOF_OLLAMA_MODEL`, a local language model chooses the lookup instead. The page says when this happened.

- The model never receives resumes, names or jobs from the database, and never writes an answer. So it cannot invent a qualification, and instructions hidden in a resume cannot reach it. What you type yourself is sent to it.
- To use it, install [Ollama](https://ollama.com), run `ollama pull llama3.2:3b`, and set `CHERRYPROOF_OLLAMA_MODEL=llama3.2:3b` in `.env`.
