from pathlib import Path


def load_data(file_path: str | Path) -> str:
    """
    Read a .txt file and return its text.

    Raises an error if the file cannot be loaded or read.
    """

    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError(f"File not found: {path}")

    if path.suffix.lower() != ".txt":
        raise ValueError(f"Only .txt file supported and found: {path.suffix}")

    try:
        text = path.read_text(encoding="utf-8")

    except UnicodeDecodeError as e:
        raise ValueError(f"File is not valid utf-8: {path}") from e

    if not text.split():
        raise ValueError(f"File is empty: {path}")

    return text
