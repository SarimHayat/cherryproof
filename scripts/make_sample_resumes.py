"""Write a few invented resumes to the "samples" folder, to try the app with."""

from app.core.config import REPO_ROOT
from talentmatch_nlp.samples import SAMPLES

folder = REPO_ROOT / "samples"
folder.mkdir(exist_ok=True)
for name, build in SAMPLES.items():
    (folder / name).write_bytes(build())
    print(f"Wrote {folder / name}")
