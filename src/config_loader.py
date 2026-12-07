import yaml
from pathlib import Path


def config_loader(config_path: str | Path) -> dict:
    """Load the config.yaml file and return its contents as a dict."""

    path = Path(config_path)
    if not path.is_file():
        raise FileNotFoundError(f"Config file not found at path: {path}")

    try:
        with path.open("r", encoding="utf-8") as f:
            config = yaml.safe_load(f)

    except yaml.YAMLError as e:
        raise ValueError(f"Invalid YAML in config file: {path}") from e

    if not isinstance(config, dict):
        raise ValueError(
            f"Config must contain key-value pairs, got: {type(config).__name__}"
        )
    return config
