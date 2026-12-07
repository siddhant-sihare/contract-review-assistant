import time
import random
import logging
from openai import APIConnectionError, APITimeoutError, APIStatusError, RateLimitError

RETRYABLE_ERROR = (APIConnectionError, APITimeoutError, RateLimitError)

logger = logging.getLogger(__name__)


def is_tryable(err: Exception) -> bool:
    """Function return true if exception from LLM call is one of the Retryable error or
    APIStatusError with status_code above or equal to 500"""

    if isinstance(err, RETRYABLE_ERROR):
        return True

    return isinstance(err, APIStatusError) and err.status_code >= 500


def call_with_retry(
    api_func, *args, max_attempts=3, initial_delay=2, max_delay=30, **kwargs
):
    """
    Call an API function and retry it if it fails with a retryable error.

    The wait between retries starts at `initial_delay` and grows after each
    failed attempt, but never exceeds `max_delay`.

    Parameters:
        api_func: Function that makes the API call.
        *args: Positional arguments passed to `api_func`.
        max_attempts: Maximum number of times to call `api_func`, including the
            first call. Defaults to 3.
        initial_delay: Seconds to wait before the first retry.
        max_delay: Maximum seconds to wait before any retry.
        **kwargs: Keyword arguments passed to `api_func`.

    Returns:
        The response returned by `api_func` on a successful call.

    Raises:
        The last exception if all attempts fail, or immediately if the error
        is not retryable.
    """

    if max_attempts < 1:
        logger.error(f"Maximum attempts less the 1: {max_attempts}")
        raise ValueError(f"Maximum attempts must be at least 1, given: {max_attempts}")

    for attempt in range(1, max_attempts + 1):
        try:
            logger.info(f"API attempt {attempt} of {max_attempts}")
            return api_func(*args, **kwargs)
        except Exception as e:
            if not is_tryable(e):
                raise

            if attempt == max_attempts:
                logger.error(f"All {max_attempts} attempts failed: {e}")
                raise
            delay = min(initial_delay * 2 ** (attempt - 1), max_delay) + random.uniform(
                0, 1
            )
            logger.warning(f"API error {e}, retrying in {delay:.1f} seconds")

            time.sleep(delay)
