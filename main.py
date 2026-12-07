import os
import sys
import logging
from pathlib import Path

from openai import OpenAI
from dotenv import load_dotenv

from src.config_loader import config_loader
from src.processor import processor

logger = logging.getLogger(__name__)

log_dir = Path("logs")
log_dir.mkdir(exist_ok=True)


def main():
    """
    Run the Contract extraction pipeline.

    Load the environment variable and config, create the OpenAI client.
    Call the 'processor' and if it fails, it prints the error and exits
    with status code 1.
    """

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(log_dir / "pipeline.log", encoding="utf-8"),
        ],
    )

    load_dotenv()
    try:
        config = config_loader(config_path="config/config.yaml")
        api_key_env_name = config["llm"]["openai_api_key_name"]

        api_key = os.getenv(api_key_env_name)

        if not api_key:
            logger.error(f"Environment variable is not saved: {api_key_env_name}")
            raise RuntimeError(f"api key not found: {api_key_env_name}")
        client = OpenAI(api_key=api_key, max_retries=0)
        processor(client=client, config=config)

    except Exception as e:
        logger.exception("Pipeline failed")
        sys.exit(1)


if __name__ == "__main__":
    main()
