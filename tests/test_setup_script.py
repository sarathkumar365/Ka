import re
from pathlib import Path

from server.config import load_config

ROOT = Path(__file__).resolve().parents[1]


def test_setup_script_writes_a_config_that_loads(tmp_path):
    script = (ROOT / "scripts" / "setup.sh").read_text()
    body = re.search(r"cat > config\.yaml <<EOF\n(.*?)\nEOF\n", script, re.DOTALL).group(1)
    path = tmp_path / "config.yaml"
    path.write_text(body.replace("$DATA", str(tmp_path / "data")))
    load_config(path)  # a fresh install must start
