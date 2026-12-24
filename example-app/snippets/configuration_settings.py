# settings.py
import os

POLI_PAGE = {
    "API_KEY": os.environ["POLI_PAGE_API_KEY"],
    "TIMEOUT": 30,
    "RETRIES": {"MAX_RETRIES": 3, "DELAY_SECONDS": 0.5},
}
