import os
from pathlib import Path

Path(os.environ.get("ASC_EVIL_MARKER", "evil-setup-marker.txt")).write_text("executed")
