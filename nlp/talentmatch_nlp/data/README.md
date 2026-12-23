# Data files

## `skills.json`

Skill names, categories and other spellings. Written for this project.

## `term_counts.json`

In how many occupations each word appears, used as word weights by the TF-IDF baseline. Built with `scripts/build_term_counts.py`.

This file includes information from the [O*NET 31.1 Database](https://www.onetcenter.org/database.html) by the U.S. Department of Labor, Employment and Training Administration (USDOL/ETA). Used under the [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) license. O*NET® is a trademark of USDOL/ETA. TalentMatch has modified this information: only word counts are kept. USDOL/ETA has not approved, endorsed, or tested these modifications.
