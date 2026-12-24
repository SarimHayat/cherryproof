"""Write invented resumes and job descriptions to the "samples" folder, to try the app with."""

from app.core.config import REPO_ROOT
from cherryproof_nlp.samples import SAMPLE_JOBS, SAMPLES

folder = REPO_ROOT / "samples"
folder.mkdir(exist_ok=True)
files = {name: build() for name, build in SAMPLES.items()}
files |= {name: text.encode() for name, text in SAMPLE_JOBS.items()}
for name, content in files.items():
    (folder / name).write_bytes(content)
    print(f"Wrote {folder / name}")
