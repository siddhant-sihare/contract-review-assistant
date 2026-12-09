from pathlib import Path

from src.data_loader import load_data
from evaluation.evaluate import load_cuad, build_answer_key, merge_key_with_result
from validator import (
    add_review_flags,
    check_consistency,
    check_keywords,
    check_quote_vs_found,
    check_quote_in_text,
    check_redacted,
    _squash,
)

if __name__ == "__main__":
    RESULT_PATH = "output/run_20261207_034059/saved_excel/result.xlsx"  # use your own
    patterns = {"non_compete": ["not compete|non-?compet|competing product|competitor"]}

    texts = {f.stem: load_data(f) for f in Path("data/contracts").glob("*.txt")}
    cuad_df = build_answer_key(load_cuad("data"), "data/contracts")
    merged_df = merge_key_with_result(cuad_df, RESULT_PATH)

    # 1. How many rows does each rule flag on its own?
    rules = {
        "consistency": lambda r: check_consistency(r),
        "keywords": lambda r: check_keywords(r, texts[r["contract"]], patterns),
        "quote_vs_found": lambda r: check_quote_vs_found(r),
        "quote_in_text": lambda r: check_quote_in_text(r, texts[r["contract"]]),
        "redacted": lambda r: check_redacted(r),
    }
    for name, rule in rules.items():
        print(name, merged_df.apply(rule, axis=1).notna().sum())

    # 2. All rules combined
    checked = add_review_flags(merged_df, texts, patterns)
    print("rows needing review:", checked["needs_review"].sum(), "of", len(checked))

    # 3. Effect on non_compete
    nc = checked[checked["clause"] == "non_compete"]
    tp = (nc["key_found"] & nc["found"]).sum()
    misses = nc["key_found"] & ~nc["found"]
    caught = (misses & nc["needs_review"]).sum()
    wasted = (nc["needs_review"] & ~nc["key_found"]).sum()
    positives = nc["key_found"].sum()

    print("non_compete misses:", misses.sum(), "| caught by flags:", caught)
    print("wasted flags:", wasted)
    print("recall before review:", round(tp / positives, 3))
    print("recall after review:", round((tp + caught) / positives, 3))
