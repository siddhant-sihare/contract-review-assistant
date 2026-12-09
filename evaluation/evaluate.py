"""
Evaluation scripts: compare the pipeline's result.xlsx with the CUAD expert labels.

This is NOT part of the pipeline. It needs the CUAD answer key, which is not
available for new contracts.
"""

from pathlib import Path
from src.data_loader import load_data
import json
import pandas as pd
import numpy as np

from validator import _squash, _has_text

# Set these to your own runs before running the __main__ block.
# NEW_RESULT: the run to evaluate (all contracts).
# OLD_RESULT: an earlier run on the first contracts, used to find the held-out ones.
NEW_RESULT = "output/run_20261207_034059/saved_excel/result.xlsx"
OLD_RESULT = "output/run_20261207_005902/saved_excel/result.xlsx"


def load_cuad(input_path):
    """
    Load the CUAD dataset and index its contracts by title.

    Parameters:
        input_path: Folder that contains CUAD_v1.json.

    Returns:
        A dict of contract title -> CUAD contract record.

    Raises:
        FileNotFoundError: If CUAD_v1.json is missing.
        json.JSONDecodeError: If the file is not valid JSON.
    """

    input_path = Path(input_path)
    CUAD_file_path = input_path / "CUAD_v1.json"
    try:
        with CUAD_file_path.open("r", encoding="utf-8") as f:
            cuad_data = json.load(f)
    except json.JSONDecodeError as e:
        print(f"Failed to load json file: {CUAD_file_path}")
        raise

    contract_by_title = {contract["title"]: contract for contract in cuad_data["data"]}

    return contract_by_title


def check_title(contract_by_title, file_path):
    """
    Find contract files whose name is not a CUAD title.

    Parameters:
        contract_by_title: Dict from load_cuad.
        file_path: Folder with the contract .txt files.

    Returns:
        A list of file names (without .txt) not found in CUAD. An empty list
        means every file matches a CUAD title, so the key can be built.

    Raises:
        FileNotFoundError: If the folder has no .txt files.
    """

    file_path = Path(file_path)

    unmatched_titles = []
    contract_files = sorted(file_path.glob("*.txt"))

    if not contract_files:
        raise FileNotFoundError(f"No .txt files found: {file_path}")

    for file in contract_files:
        file_title = file.stem
        if file_title not in contract_by_title:
            unmatched_titles.append(file_title)
    return unmatched_titles


def check_text_matches(contract_by_title, filepath):
    """
    Find contract files whose text differs from the CUAD text of the same title.

    Parameters:
        contract_by_title: Dict from load_cuad.
        filepath: Folder with the contract .txt files.

    Returns:
        A list of file names whose text differs. Whitespace is ignored, so
        line-break differences do not count. Run check_title first: a title
        missing from CUAD raises a KeyError here.

    Raises:
        FileNotFoundError: If the folder has no .txt files.
    """

    filepath = Path(filepath)

    contract_files = sorted(filepath.glob("*.txt"))

    if not contract_files:
        raise FileNotFoundError("No .txt file found")
    unmatched_text = []
    for contract in contract_files:
        file_name = contract.stem
        if " ".join(load_data(contract).split()) != " ".join(
            contract_by_title[file_name]["paragraphs"][0]["context"].split()
        ):
            unmatched_text.append(file_name)
    return unmatched_text


# CUAD has 41 clause categories; the pipeline screens only these 8.
# Keys are CUAD's category names, values are the pipeline's clause names.
category_map = {
    "Parties": "parties",
    "Governing Law": "governing_law",
    "Agreement Date": "agreement_date",
    "Expiration Date": "expiration_date",
    "Renewal Term": "renewal_term",
    "Termination For Convenience": "termination_for_convenience",
    "Cap On Liability": "cap_on_liability",
    "Non-Compete": "non_compete",
}


def build_answer_key(contract_by_title, file_path):
    """
    Build the answer key: one row per contract and clause, from the CUAD labels.

    Parameters:
        contract_by_title: Dict from load_cuad.
        file_path: Folder with the contract .txt files; only these are included.

    Returns:
        A DataFrame with contract, clause, key_found (True if CUAD marks the
        clause present) and key_text (the labelled spans joined with "; ").

    Raises:
        FileNotFoundError: If the folder has no .txt files.
    """

    file_path = Path(file_path)

    contract_files = sorted(file_path.glob("*.txt"))
    if not contract_files:
        raise FileNotFoundError("No .txt file found")

    rows_for_contract = []

    for contract in contract_files:
        file_name = contract.stem
        if file_name in contract_by_title:
            qass = contract_by_title[file_name]["paragraphs"][0]["qas"]

            for qas in qass:
                # A CUAD question id looks like "<title>__<Category>".
                key = qas["id"].split("__")[-1]
                if key in category_map:
                    rows_for_contract.append(
                        {
                            "contract": file_name,
                            "clause": category_map[key],
                            "key_found": not qas["is_impossible"],
                            "key_text": "; ".join(
                                [ans["text"] for ans in qas["answers"]]
                            ),
                        }
                    )
    return pd.DataFrame(rows_for_contract)


def merge_key_with_result(cuad_df, file_path):
    """
    Join the answer key to the pipeline's result.xlsx on contract and clause.

    Parameters:
        cuad_df: DataFrame from build_answer_key.
        file_path: Path to the run's result.xlsx.

    Returns:
        The merged DataFrame. It uses an outer merge with an indicator, so a
        row missing on either side shows up in the _merge column instead of
        disappearing. Every row should be "both".
    """

    file_path = Path(file_path)
    result_df = pd.read_excel(file_path)

    merged_df = pd.merge(
        result_df, cuad_df, on=["contract", "clause"], how="outer", indicator=True
    )
    return merged_df


def get_error(merged_df):
    """Return the rows where the pipeline's found differs from the key's key_found."""

    return merged_df[merged_df["found"] != merged_df["key_found"]]


def check_key_consistency(answer_key_df):
    """
    Sanity-check the answer key itself.

    Returns:
        Two DataFrames: rows marked present with no text, and rows marked
        absent that still have text. Both should be empty if the key is clean.
    """
    found_without_text = answer_key_df[
        answer_key_df["key_found"] & (answer_key_df["key_text"] == "")
    ]
    text_without_found = answer_key_df[
        ~answer_key_df["key_found"] & (answer_key_df["key_text"] != "")
    ]
    return found_without_text, text_without_found


def score_result(merged_df):
    """
    Score clause presence: how often found agrees with the key.

    Each row is a true positive (tp), false positive (fp), false negative (fn)
    or true negative (tn). Recall matters most in contract review, because a
    missed clause is worse than an extra flag.

    Parameters:
        merged_df: DataFrame from merge_key_with_result.

    Returns:
        A table with one row per clause plus an "All" row, with the four
        counts and accuracy, precision and recall, rounded to 3 places.
    """

    df = merged_df.copy()
    conditions = [
        (df["key_found"]) & (~df["found"]),
        (~df["key_found"]) & (df["found"]),
        (df["key_found"]) & (df["found"]),
        (~df["key_found"]) & (~df["found"]),
    ]

    choices = ["fn", "fp", "tp", "tn"]

    df["outcome"] = np.select(conditions, choices, default="")
    # reindex keeps all four columns even if a clause has none of an outcome.
    counts = (
        df.groupby("clause")["outcome"]
        .value_counts()
        .unstack(fill_value=0)
        .reindex(columns=["tp", "fp", "fn", "tn"], fill_value=0)
    )
    counts.loc["All"] = counts.sum()
    counts["accuracy"] = (counts["tp"] + counts["tn"]) / (
        counts["tp"] + counts["tn"] + counts["fp"] + counts["fn"]
    )
    counts["precision"] = counts["tp"] / (counts["tp"] + counts["fp"])
    counts["recall"] = counts["tp"] / (counts["tp"] + counts["fn"])

    return counts.round(3)


def value_match_keys(value, key_text):
    """
    Return True if the extracted value appears inside the key text.

    The CUAD key text is the labelled span from the contract, usually longer
    than the model's cleaned-up answer, so this tests containment, not
    equality. Both sides are squashed first (lowercase, letters and digits
    only), so spacing and punctuation differences do not matter. Empty values
    return False.
    """
    if _has_text(value) and _has_text(key_text):
        return _squash(value) in _squash(key_text)
    return False


def parties_check(value, key_text):
    """
    Return True if every party name in value appears inside the key text.

    value holds several names joined with ";", so each name is checked
    separately. This also catches extra names the key does not have.
    """
    if not (_has_text(value) and _has_text(key_text)):
        return False
    squashed_key = _squash(key_text)
    return all(_squash(name) in squashed_key for name in value.split(";"))


def score_values(df, match_func=value_match_keys):
    """
    Check whether the extracted values are supported by the key text.

    Only rows where both the pipeline and the key say the clause exists are
    checked; missing clauses are already counted in score_result.

    Parameters:
        df: Merged DataFrame, already limited to the clauses to check.
        match_func: Function(value, key_text) -> bool. Use parties_check for
            the parties clause.

    Returns:
        A tuple (unmatched, matched, checked): the failing rows as dicts, and
        dicts of clause -> number matched and clause -> number checked.
        Read the failing rows by hand: many are formatting or wording
        differences, not real errors.
    """
    df = df[df["found"] & df["key_found"]]
    checked = df["clause"].value_counts().to_dict()
    unmatched = []
    matching_count_with_clause = {}
    for _, row in df.iterrows():
        if not match_func(row["value"], row["key_text"]):
            unmatched.append(
                {
                    "contract": row["contract"],
                    "clause": row["clause"],
                    "value": row["value"],
                    "key_text": row["key_text"],
                }
            )
        else:
            clause = row["clause"]
            matching_count_with_clause[clause] = (
                matching_count_with_clause.get(clause, 0) + 1
            )

    return unmatched, matching_count_with_clause, checked


if __name__ == "__main__":
    print(
        value_match_keys(
            "State of New York", "governed by the laws of the State of New York"
        )
    )

    cuad_df = build_answer_key(load_cuad("data"), "data/contracts")
    merged_df = merge_key_with_result(cuad_df, NEW_RESULT)
    # clauses = [
    #     "governing_law",
    #     "agreement_date",
    #     "expiration_date",
    #     "renewal_term",
    # ]
    # gl = merged_df[merged_df["clause"].isin(clauses)]
    # unmatched, matched, checked = score_values(gl)
    # print(checked, matched)
    # for row in unmatched:
    #     print(row["contract"])
    #     print("value:   ", row["value"])
    #     print("key_text:", row["key_text"])
    #     print("-" * 40)
    # print(f"Unmatched title: {check_title(load_cuad('data'), 'data/contracts')}")
    # print(f"Unmatched text: {check_text_matches(load_cuad('data'), 'data/contracts')}")

    # pa = merged_df[merged_df["clause"] == "parties"]
    # unmatched, matched, checked = score_values(pa, match_func=parties_check)
    # print(checked, matched)
    # for row in unmatched:
    #     print(row["contract"])
    #     print("value:   ", row["value"])
    #     print("key_text:", row["key_text"])
    #     print("-" * 40)

    # Held-out contracts: those in the new run that were not in the old run.
    # old_df = pd.read_excel(OLD_RESULT)
    # new_df = pd.read_excel(NEW_RESULT)
    # old_title = old_df["contract"].unique()
    # new_title = [t for t in new_df["contract"].unique() if not t in old_title]
    # print(len(new_title))
    # subset_df = merged_df[merged_df["contract"].isin(new_title)]
    # score_df = score_result(subset_df)
    # print(score_df)

    # misses = subset_df[(subset_df["key_found"] == True) & (subset_df["found"] == False)]
    # print(len(misses))  # should be 4
    # print(misses[["contract", "clause", "needs_review", "review_reason"]])

    # print(subset_df["needs_review"].sum())

    score_df = score_result(merged_df)
    print(score_df)
