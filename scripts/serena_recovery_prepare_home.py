import sys
from pathlib import Path

import yaml


home, project, node, pyright = map(Path, sys.argv[1:])
config_path = home / "serena_config.yml"
config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
config["projects"] = []
config["trusted_project_path_patterns"] = [str(project)]
config["enable_web_dashboard"] = False
config["open_web_dashboard"] = False
config["gui_log_window"] = False
config["ls_specific_settings"] = {
    "python": {
        "ls_base_cmd": [str(node), str(pyright)],
    }
}
config_path.write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
