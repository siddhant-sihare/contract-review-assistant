# Contract Review Pipeline

This project is an LLM pipeline that reads commercial contract text files (from the public CUAD dataset) and extracts 8 clause types: governing law, parties, dates (agreement and expiration), renewal terms, liability cap, termination for convenience and non-compete. It also validates the model's output with rule-based checks and flags rows that need human review. It was evaluated against CUAD's expert labels.

## Results

The pipeline was evaluated against CUAD's expert labels on 60 contracts. 15 of them were not used while writing the prompts and validation rules (the held-out set), so those are the fairest results.

### Held-out set: 15 contracts, 120 clause checks

| Metric | Result |
|---|---|
| Accuracy | 0.967 (116 of 120) |
| Precision | 1.000 |
| Recall | 0.938 |

Precision means: when the pipeline says a clause exists, how often it is correct. Recall means: of the clauses that really exist, how many it finds.

### Extracted values

For clauses that both the pipeline and CUAD marked as present, 97.4% of the extracted values (225 of 231) were supported by the annotated text, after manually reviewing the mismatches.

### Per clause: all 60 contracts

| Clause | TP | FP | FN | TN | Accuracy | Precision | Recall |
|---|---|---|---|---|---|---|---|
| agreement_date | 59 | 0 | 0 | 1 | 1.000 | 1.000 | 1.000 |
| cap_on_liability | 26 | 3 | 2 | 29 | 0.917 | 0.897 | 0.929 |
| expiration_date | 46 | 4 | 2 | 8 | 0.900 | 0.920 | 0.958 |
| governing_law | 51 | 1 | 0 | 8 | 0.983 | 0.981 | 1.000 |
| non_compete | 11 | 0 | 6 | 43 | 0.900 | 1.000 | 0.647 |
| parties | 60 | 0 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| renewal_term | 15 | 1 | 0 | 44 | 0.983 | 0.938 | 1.000 |
| termination_for_convenience | 15 | 3 | 4 | 38 | 0.883 | 0.833 | 0.789 |
| **All** | **283** | **12** | **14** | **171** | **0.946** | **0.959** | **0.953** |

45 of these 60 contracts were used while tuning, so these numbers are more optimistic than the held-out results above. `non_compete` and `termination_for_convenience` have the lowest recall; see Known limitations.

## How it works

The schema is defined once; the remaining steps run for every contract.

1. Define a pydantic schema for the 8 clauses. It sets the fields the model must return and the rules for each clause.
2. Load the contract text.
3. Build the prompt and call the model with the schema. Retries handle temporary API errors, and a cache means the same contract is never paid for twice.
4. Parse the model's answer into the schema.
5. Flatten the result into 8 rows per contract, one per clause.
6. Validate each row with rule-based checks, and flag the rows that need human review.
7. Save the results and any errors to Excel files, with a run log.

## Setup and usage

### 1. Clone the repo and create a virtual environment

```
git clone https://github.com/siddhant-sihare/contract-review-assistant.git
cd contract-review-assistant
python -m venv venv
venv\Scripts\activate
```

On macOS or Linux, activate with `source venv/bin/activate` instead.

### 2. Install the packages

```
pip install -r requirements.txt
```

### 3. Add your API key

Copy `.env.example` to `.env` and put your OpenAI key in it:

```
OPENAI_API_KEY=your-openai-api-key
```

The `.env` file is ignored by git, so your key is never pushed.

### 4. Get the CUAD dataset

Download CUAD v1 from the [Atticus Project](https://www.atticusprojectai.org/cuad). Put `CUAD_v1.json` in the `data/` folder and the contract text files in `data/contracts/`.

### 5. Run the pipeline

```
python main.py
```

Results are saved in `output/run_<timestamp>/`: parsed JSON, an Excel file with the results, a file with any errors, and a run log. The model's raw answers are cached, so running the same contracts again costs nothing.

### 6. Run the tests

```
python -m pytest
```

### 7. Evaluate against CUAD's labels

Open `evaluation/evaluate.py` and set `NEW_RESULT` (and `OLD_RESULT` for the held-out comparison) to the `result.xlsx` files of your runs. Then run:

```
python -m evaluation.evaluate
```

The `-m` is needed because the script imports from other project folders, so it must be run from the project root.

## Evaluation

CUAD's expert labels act as the answer key. For each contract and clause, the key says whether the clause is present and which text supports it. Each of the 8 rows per contract is compared with the key and counted as a true positive, false positive, false negative or true negative. Accuracy, precision and recall come from those counts.

45 of the 60 contracts were used while tuning the prompts and validator rules. The other 15 were never looked at, and they were scored with the prompts and rules frozen. The held-out numbers in the Results section come from these 15 contracts.

Extracted values (dates, parties, governing law and so on) are checked separately. A value counts as supported if it appears in CUAD's annotated text after removing case, spaces and punctuation. Mismatches were read by hand.

```
python -m evaluation.evaluate
```

The evaluation needs the CUAD answer key, so it is not part of the pipeline. The validator is different: it needs no answer key, so it runs inside the pipeline.

## Known limitations

- **The CUAD labels are not always right.** For unclear clauses, the experts and the model can both be reasonable and still disagree. Two of the four held-out misses were like this.
- **Hidden text.** Many contracts hide names and dates as `[***]`, so some clauses cannot be judged.
- **Non-competes are often missed.** Recall is 0.647 on 60 contracts and 0.5 on the held-out 15. They are often short lines inside other clauses.
- **Termination is checked for the whole agreement only.** Ending just one part, like a sub-license, is missed.
- **The validator misses most errors.** It caught 1 of the 4 held-out misses, so a person must still review the results.
- **Values can be incomplete.** For amendments, the agreement date is sometimes the original date, and some results list extra party names.
- **The expiration value is a sentence, not a date.** A later version will fix this.
- **Small test.** 60 contracts, with 15 held out, is too few for exact numbers.

## Cost

The pipeline uses `gpt-5.4-mini` ($0.75 per 1M input tokens, $4.50 per 1M output tokens). A contract costs about 1.7 to 1.9 cents, so running 60 contracts costs about $1.

Each contract's raw response is cached, so re-running the same contracts costs nothing. A spend limit stops the run if the total cost passes the value set in `config/config.yaml` (`limit.max_cost_usd`).