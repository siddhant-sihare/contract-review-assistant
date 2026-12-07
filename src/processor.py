from pathlib import Path
import time
import json
from datetime import datetime
import logging

from src.data_loader import load_data
from src.data_saver import save_json, parse_and_save, save_run_logs, safe_name
from src.model import ContractScreening
from src.prompt_builder import SYSTEM_PROMPT, build_prompt
from src.retry_handler import call_with_retry
from src.call_llm import call_llm
from validator import add_review_flags_to_rows

logger = logging.getLogger(__name__)


def process_contract(
    file_path, contract_text, client, config, cache_folder, run_folder
):
    """
    Process one contract: return its extracted data from the cache, or from a new API call if it is not cached.

    Parameters:
        file_path: Path to the contract .txt file.
        contract_text: Text of the contract to be processed
        client: OpenAI client used for the API call.
        config: Config dict loaded from config.yaml.
        cache_folder: Cache version folder name, e.g. "v1".
        run_folder: Folder of the current run, where the parsed JSON is saved.

    Returns:
        A dict with contract_id, from_cache, token counts, and the parsed fields.

    Raises:
        RuntimeError: If the model refuses or returns no parsed result.
    """

    file_path = Path(file_path)

    output = config["output"]
    retry = config["retry"]

    contract_id = file_path.stem

    # Check if raw response already present in cache folder
    cache_path = Path(output["output_path"]) / output["raw_response"] / cache_folder
    cache_path.mkdir(exist_ok=True, parents=True)

    cache_file = cache_path / f"{safe_name(contract_id)}_raw.json"

    found_in_cache = cache_file.is_file()

    raw = None
    from_cache = False
    if found_in_cache:
        try:
            with cache_file.open("r", encoding="utf-8") as f:
                raw = json.load(f)
            from_cache = True
            logger.info(f"Loaded from cache: {contract_id}")
        except json.JSONDecodeError:
            logger.error(f"Corrupt cache file, calling API again: {cache_file}")

    if raw is None:
        user_prompt = build_prompt(contract_text=contract_text)
        logger.info(f"Making Api call: {contract_id}")
        response = call_with_retry(
            api_func=call_llm,
            client=client,
            model=config["llm"]["model"],
            system_prompt=SYSTEM_PROMPT,
            user_prompt=user_prompt,
            response_format=ContractScreening,
            max_attempts=retry["max_attempts"],
            initial_delay=retry["initial_delay"],
            max_delay=retry["max_delay"],
        )
        raw = response.model_dump(mode="json", warnings=False)
        logger.info(
            f"Saving API call raw response in cache folder as json: {cache_path}"
        )
        save_json(
            output_path=cache_path,
            file_name=f"{safe_name(contract_id)}_raw",
            data=raw,
        )

    message = raw["choices"][0]["message"]

    if message.get("refusal"):
        raise RuntimeError(f"Model refusal: {message.get('refusal')}")

    if message.get("parsed") is None:
        raise RuntimeError("No parsed response returned by model")

    parsed = message.get("parsed")

    logger.info(f"Saving API call parsed response in run folder as json: {run_folder}")
    save_json(
        output_path=Path(run_folder) / output["parsed_response"],
        file_name=f"{safe_name(contract_id)}_parsed",
        data=parsed,
    )
    if not from_cache:
        token_usage = raw.get("usage")
    else:
        token_usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}

    return {
        "contract_id": contract_id,
        "from_cache": from_cache,
        "prompt_token": token_usage["prompt_tokens"],
        "completion_token": token_usage["completion_tokens"],
        "total_token": token_usage["total_tokens"],
        **parsed,
    }


def flatten(contract_name, data):
    """
    Convert one contract's parsed result into a flat list of rows, one row per clause.

    Parameters:
        contract_name: Contract id, used in the "contract" column.
        data: Parsed result dict for the contract.

    Returns:
        A list of 8 dicts, each with contract, clause, found, value, quote and reasoning.
    """

    data_fields = [
        ("parties", "parties_evidence"),
        ("governing_law", "governing_law_evidence"),
        ("agreement_date", "agreement_date_evidence"),
        ("expiration_date", "expiration_date_evidence"),
        ("renewal_term", "renewal_term_evidence"),
        (None, "termination_for_convenience"),
        (None, "cap_on_liability"),
        (None, "non_compete"),
    ]
    ## contract, clause, found, value, quote, reasoning
    flat_parsed = []

    for val, evidence in data_fields:
        if val is not None:
            clause = val
            value = data.get(val)
            if isinstance(value, list):
                value = "; ".join(value)
        else:
            clause = evidence
            value = None
        found = data.get(evidence)["found"]
        quote = data.get(evidence)["supporting_quote"]
        reasoning = data.get(evidence)["reasoning"]

        flat_parsed.append(
            {
                "contract": contract_name,
                "clause": clause,
                "found": found,
                "value": value,
                "quote": quote,
                "reasoning": reasoning,
            }
        )

    return flat_parsed


def processor(client, config):
    """
    Run the pipeline: process every contract in the input file and save the result.

    For each contract it uses cache or makes API call, saves the parsed json, collects the flattened rows.
    A failure in one contract is recorded and does not stop the run.
    At the end it writes the results excel, errors excel and run logs in .md file.

    Parameters:
        client: OpenAI client to make API calls.
        config: config dict loaded from config.yaml.

    Returns:
        The run_details dict (status, duration, contract counts, token counts, estimated cost).

    Raises:
        FileNotFoundError: If the input folder has no .txt contract file.
        RuntimeError: If saving the Excel files failed (raised after the run log is saved).

    """

    start_time = time.perf_counter()
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    start_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    output = config["output"]
    source_path = config["input"]["source_path"]
    gpt_5_4_mini = config["model"]["gpt-5.4-mini"]
    pattern = config["review"]["keyword_patterns"]
    contract_files = sorted(Path(source_path).glob("*.txt"))

    if not contract_files:
        logger.error(f"No .txt file found in input folder: {source_path}")
        raise FileNotFoundError(f"No .txt file found: {source_path}")

    run_folder = Path(output["output_path"]) / f"run_{run_id}"
    run_folder.mkdir(parents=True)

    cache_folder = config["cache"]["cache_version"]

    results, errors = [], []
    from_cache = 0
    prompt_tokens = 0
    completion_token = 0
    total_tokens = 0
    contracts_ok = 0
    estimated_total_cost = 0
    for i, file_path in enumerate(contract_files):
        if estimated_total_cost >= config["limit"]["max_cost_usd"]:
            logger.warning(
                f"Cost limit reached({estimated_total_cost:.3f}). skipping the remaining contracts"
            )
            for skipped in contract_files[i:]:
                errors.append(
                    {
                        "contract_id": skipped.stem,
                        "error type": "CostLimit",
                        "error": "skipped: cost limit reached",
                    }
                )
            break
        contract_name = file_path.stem
        file_path = Path(file_path)
        logger.info(f"Processing the contract: {contract_name}")
        try:
            contract_text = load_data(file_path=file_path)
            res = process_contract(
                file_path=file_path,
                contract_text=contract_text,
                client=client,
                config=config,
                cache_folder=cache_folder,
                run_folder=run_folder,
            )
            rows = add_review_flags_to_rows(
                rows=flatten(contract_name=contract_name, data=res),
                contract_text=contract_text,
                patterns=pattern,
            )
            flagged = sum(row["needs_review"] for row in rows)
            if flagged:
                logger.info(f"{flagged} rows flagged for review: {contract_name}")
            results.extend(rows)
            from_cache += res["from_cache"]
            prompt_tokens += res["prompt_token"]
            completion_token += res["completion_token"]
            total_tokens += res["total_token"]
            estimated_total_cost += (res["prompt_token"] / 1_000_000) * gpt_5_4_mini[
                "input_token_cost"
            ] + (res["completion_token"] / 1_000_000) * gpt_5_4_mini[
                "output_token_cost"
            ]
            contracts_ok += 1

        except Exception as e:
            logger.exception(f"Processing failed for contract {contract_name}")
            errors.append(
                {
                    "contract_id": contract_name,
                    "error type": type(e).__name__,
                    "error": str(e),
                }
            )

    # Save results and errors to xlsx file

    export_error = None

    try:
        if results:
            parse_and_save(
                output_path=run_folder / output["excel_path"],
                file_name="result",
                data=results,
            )
        if errors:
            parse_and_save(
                output_path=run_folder / output["excel_path"],
                file_name="error",
                data=errors,
            )

    except Exception as e:
        export_error = str(e)

    # Build status

    if export_error:
        status = "failed"
    elif errors:
        status = "completed with errors"
    else:
        status = "successful"

    # Build run logs
    run_details = {
        "run_id": run_id,
        "status": status,
        "started_at": start_at,
        "duration_minutes": f"{(time.perf_counter() - start_time) / 60:.2f} minutes",
        "contracts_total": len(contract_files),
        "contracts_ok": contracts_ok,
        "contracts_from_cache": from_cache,
        "contracts_failed": len(errors),
        "input_tokens": prompt_tokens,
        "output_tokens": completion_token,
        "estimated_cost_usd": f"{(prompt_tokens / 1_000_000) * gpt_5_4_mini['input_token_cost'] + (completion_token / 1_000_000) * gpt_5_4_mini['output_token_cost']:.3f} USD",
    }

    save_run_logs(
        output_path=run_folder / output["log_path"],
        log_file_name="run_logs",
        run_details=run_details,
    )

    if export_error:
        logger.error(f"Failed to save excel output: {export_error}")
        raise RuntimeError(f"Failed to save excel output: {export_error}")
    logger.info(
        "Pipeline finished|Total: %d|Successful: %d|Failed: %d|Total time: %s|Total tokens: %d|Total cost: %s",
        run_details["contracts_total"],
        run_details["contracts_ok"],
        run_details["contracts_failed"],
        run_details["duration_minutes"],
        total_tokens,
        run_details["estimated_cost_usd"],
    )

    return run_details
