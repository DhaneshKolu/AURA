
import logging
import time
from contextlib import contextmanager


logger = logging.getLogger("uvicorn.error")


@contextmanager
def profile(operation: str):
    start_time = time.perf_counter()
    status = "SUCCESS"

    try:
        yield

    except BaseException:
        status = "FAILED"
        raise

    finally:
        elapsed_ms = (
            time.perf_counter() - start_time
        ) * 1000

        logger.info(
            "[PERF] %s | %.2f ms | %s",
            operation,
            elapsed_ms,
            status,
        )
