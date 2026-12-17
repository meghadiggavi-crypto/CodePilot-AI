
import time


def generate_with_retry(client, max_retries=3, delay=5, **kwargs):
    """
    Retry Gemini API requests up to three times.
    """

    for attempt in range(max_retries):
        try:
            return client.models.generate_content(**kwargs)

        except Exception as error:
            print(
                f"Gemini API attempt {attempt + 1} "
                f"of {max_retries} failed: {error}"
            )

            if attempt == max_retries - 1:
                raise

            time.sleep(delay)
