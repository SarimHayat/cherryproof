"""Make the two font files for PDFs from the web font of the website.

uv run --no-project --with fonttools --with brotli python scripts/make_fonts.py
"""

from pathlib import Path
from tempfile import TemporaryDirectory

from fontTools.merge import Merger
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

ROOT = Path(__file__).parents[1]
SOURCE = ROOT / "frontend/node_modules/@fontsource-variable/plus-jakarta-sans/files"
TARGET = ROOT / "backend/app/assets/fonts"


def main() -> None:
    for name, weight in (("Regular", 400), ("SemiBold", 600)):
        with TemporaryDirectory() as folder:
            parts = []
            for letters in ("latin", "latin-ext"):
                web = TTFont(SOURCE / f"plus-jakarta-sans-{letters}-wght-normal.woff2")
                font = instantiateVariableFont(web, {"wght": weight})
                # Shapes that join letters, such as "fi", look good but cannot be searched or
                # copied from a PDF.
                if "GSUB" in font:
                    del font["GSUB"]
                font.flavor = None
                parts.append(str(Path(folder) / f"{letters}.ttf"))
                font.save(parts[-1])
            Merger().merge(parts).save(TARGET / f"PlusJakartaSans-{name}.ttf")


if __name__ == "__main__":
    main()
