from django.dispatch import Signal

poli_page_retry: Signal  # receivers get sender, event: RetryEvent
poli_page_error: Signal  # receivers get sender, error: PoliPageError
