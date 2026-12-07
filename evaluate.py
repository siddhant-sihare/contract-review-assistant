from pathlib import Path
from src.config_loader import config_loader
from src.data_loader import load_data
import json
import pandas as pd
import numpy as np


def load_cuad(input_path):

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

    file_path = Path(file_path)
    result_df = pd.read_excel(file_path)

    merged_df = pd.merge(
        result_df, cuad_df, on=["contract", "clause"], how="outer", indicator=True
    )
    return merged_df


def get_error(merged_df):

    return merged_df[merged_df["found"] != merged_df["key_found"]]


def check_key_consistency(answer_key_df):
    found_without_text = answer_key_df[
        answer_key_df["key_found"] & (answer_key_df["key_text"] == "")
    ]
    text_without_found = answer_key_df[
        ~answer_key_df["key_found"] & (answer_key_df["key_text"] != "")
    ]
    return found_without_text, text_without_found


def score_result(merged_df):

    df = merged_df.copy()
    conditions = [
        (df["key_found"]) & (~df["found"]),
        (~df["key_found"]) & (df["found"]),
        (df["key_found"]) & (df["found"]),
        (~df["key_found"]) & (~df["found"]),
    ]

    choices = ["fn", "fp", "tp", "tn"]

    df["outcome"] = np.select(conditions, choices, default="")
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


if __name__ == "__main__":
    cuad_df = build_answer_key(load_cuad("data"), "data/contracts")
    merged_df = merge_key_with_result(
        cuad_df, "output/run_20261207_034059/saved_excel/result.xlsx"
    )
    print(f"Unmatched title: {check_title(load_cuad('data'), 'data/contracts')}")
    print(f"Unmatched text: {check_text_matches(load_cuad('data'), 'data/contracts')}")
    old_df = pd.read_excel(
        r"C:\Users\Siddhant\genai_agenticai\Projects\contract-review-assistant\output\run_20261207_005902\saved_excel\result.xlsx"
    )
    new_df = pd.read_excel(
        r"C:\Users\Siddhant\genai_agenticai\Projects\contract-review-assistant\output\run_20261207_034059\saved_excel\result.xlsx"
    )

    old_title = old_df["contract"].unique()
    new_title = [t for t in new_df["contract"].unique() if not t in old_title]
    print(len(new_title))
    subset_df = merged_df[merged_df["contract"].isin(new_title)]
    score_df = score_result(subset_df)
    print(score_df)

    misses = subset_df[(subset_df["key_found"] == True) & (subset_df["found"] == False)]
    print(len(misses))  # should be 4
    print(misses[["contract", "clause", "needs_review", "review_reason"]])

    print(subset_df["needs_review"].sum())
    misses.to_excel("misses.xlsx", index=False)
