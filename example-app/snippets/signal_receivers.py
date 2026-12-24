# invoices/signals.py
import logging
from typing import Any

from django.dispatch import receiver
from poli_page import PoliPageError, RetryEvent

from django_poli_page.signals import poli_page_error, poli_page_retry

logger = logging.getLogger("poli_page")


@receiver(poli_page_retry)
def log_retry(sender: type, event: RetryEvent, **kwargs: Any) -> None:
    logger.warning("retry %s in %sms: %s", event.attempt, event.delay_ms, event.reason.code)


@receiver(poli_page_error)
def log_error(sender: type, error: PoliPageError, **kwargs: Any) -> None:
    logger.error("%s request_id=%s: %s", error.code, error.request_id or "-", error.message)
