import os
import tempfile
from pathlib import Path

# config.py reads these at import time, so they must be set before any test module loads.
root = Path(tempfile.mkdtemp(prefix="shorts-tests-"))
for name in ("output", "uploads", "static"):
    os.environ[f"{name.upper()}_DIR"] = str(root / name)
(root / "static" / "assets").mkdir(parents=True)
(root / "static" / "index.html").write_text("<html>spa</html>")
(root / "static" / "assets" / "main.js").write_text("console.log(1)")
for key in ("GEMINI_API_KEY", "FAL_API_KEY", "ELEVENLABS_API_KEY", "UPLOAD_POST_API_KEY", "AWS_ACCESS_KEY_ID"):
    os.environ[key] = ""
