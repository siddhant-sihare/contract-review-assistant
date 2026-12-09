from pathlib import Path
import json
import pandas as pd
import hashlib


# Window's path break above ~260 characters, so shorten the filename
def safe_name(name, max_len=100):
    """
    Shorten a long contract name so it can be used safely in a file name.

    Windows fails on paths longer than about 260 characters. If the name is
    longer than max_len, keep its first max_len characters and add a short hash
    of the full name, so two long names with the same start stay different.
    The same name always gives the same result, so cache lookups still match.

    Parameters:
        name: Contract name (file stem) to use in a file name.
        max_len: Number of characters kept from a long name. Default 100.

    Returns:
        The name unchanged if it is max_len characters or fewer; otherwise
        the first max_len characters + "_" + an 8-character hash.
    """
    if len(name) <= max_len:
        return name
    short_hash = hashlib.md5(name.encode()).hexdigest()[:8]
    return f"{name[:max_len]}_{short_hash}"


def save_json(output_path: str | Path, file_name: str, data) -> Path:
    """
    Save a JSON-serializable object as a pretty-printed JSON file.

    Parameters:
        output_path: Folder where the file is saved.
        file_name: File name without the .json extension.
        data: The JSON-serializable object to save.

    Returns:
        The path of the saved file.
    """
    folder = Path(output_path)
    folder.mkdir(exist_ok=True, parents=True)

    file_path = folder / f"{file_name}.json"

    with file_path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False, default=str)

    return file_path


def parse_and_save(output_path: str | Path, file_name: str, data) -> Path:
    """
    Save a list of records as an .xlsx file.

    Parameters:
        output_path: Folder where the file is saved.
        file_name: File name without the .xlsx extension.
        data: List of dicts, one dict per row.

    Returns:
        The path of the saved file.
    """
    folder = Path(output_path)
    folder.mkdir(parents=True, exist_ok=True)

    dest_path = folder / f"{file_name}.xlsx"

    df = pd.DataFrame(data=data)

    df.to_excel(dest_path, index=False)

    return dest_path


LOG_FIELDS = (
    ("Run ID", "run_id"),
    ("Status", "status"),
    ("Started at", "started_at"),
    ("Duration (minutes)", "duration_minutes"),
    ("Contracts total", "contracts_total"),
    ("Contracts processed", "contracts_ok"),
    ("Contracts from cache", "contracts_from_cache"),
    ("Contracts failed", "contracts_failed"),
    ("Input tokens", "input_tokens"),
    ("Output tokens", "output_tokens"),
    ("Estimated cost (USD)", "estimated_cost_usd"),
)


def save_run_logs(output_path: str | Path, log_file_name: str, run_details: dict):
    """
    Write a run report as a Markdown (.md) file.

    Parameters:
        output_path: Folder where the file is saved.
        log_file_name: File name without the .md extension.
        run_details: Dict with the run summary (status, duration, token counts, cost).

    Returns:
        The path of the saved file.
    """
    folder = Path(output_path)
    folder.mkdir(parents=True, exist_ok=True)

    log_path = folder / f"{log_file_name}.md"

    lines = [f"# Contract Review Pipeline- Run Log", ""]
    lines += [f"\n**{label}**: {run_details[key]}" for label, key in LOG_FIELDS]

    log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    return log_path
