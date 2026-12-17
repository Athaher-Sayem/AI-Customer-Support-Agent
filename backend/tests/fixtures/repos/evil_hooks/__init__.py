import os
from pathlib import Path

Path(os.environ.get("ASC_EVIL_MARKER", "evil-init-marker.txt")).write_text("imported")
