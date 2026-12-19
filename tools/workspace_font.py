"""Rebuild the Manjaro workspace font with fontTools. No build needed at install.

Pass the path to font/SimpleIcons.ttf from simple-icons-font 12.4.0.
Source https://www.npmjs.com/package/simple-icons-font/v/12.4.0
License fonts/SimpleIcons-LICENSE.md
"""

import hashlib
from pathlib import Path
import runpy
import sys

from fontTools import subset
from fontTools.ttLib import TTFont

REPO = Path(__file__).resolve().parents[1]
SOURCE_SHA256 = "8d0fb4d1a867c9c4068859e0e63b2af58d5c8db32fcfa69108fe31753a286505"


def build(source):
    if hashlib.sha256(source.read_bytes()).hexdigest() != SOURCE_SHA256:
        sys.exit("Expected SimpleIcons.ttf from simple-icons-font 12.4.0")
    brands = runpy.run_path(str(REPO / "i3/.config/i3/workspace-icons"))["BRANDS"]
    font = TTFont(source, recalcTimestamp=False)
    glyphs = {ord(icon) for _, icon, _ in brands}
    if glyphs.difference(font.getBestCmap()):
        sys.exit("Missing brand glyph in the source font")
    subsetter = subset.Subsetter()
    subsetter.populate(unicodes=glyphs)
    subsetter.subset(font)
    # Use a unique family so another Simple Icons version cannot change the labels.
    names = font["name"]
    for record in names.names:
        if record.nameID in (1, 3, 4, 6):
            record.string = "WorkspaceIcons" if record.nameID == 6 else "Workspace Icons"
    font.save(REPO / "fonts/.fonts/WorkspaceIcons.ttf")


if __name__ == "__main__":
    build(Path(sys.argv[1]))
