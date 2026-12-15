"""ARE 0.9 privacy fail-closed adapter for the historical bug-report UI.

The signed 0.8.4 bug_reports.py and ui/bug_report.py assume GitHub Issues and
feedback-attachments are PRIVATE. The repository became PUBLIC in Dec 2026.
Never upload report text, diagnostics or screenshots to that destination.
Local report creation, queue and preview remain usable. A separately verified
private recipient is required before re-enabling transmission.
"""
from bug_reports import ReportError

BLOCK_REASON = (
    "Отчёт сохранён локально, но отправка отключена: основной GitHub-"
    "репозиторий теперь публичный. Личные сообщения и скриншоты нельзя "
    "передавать в него. Нужен отдельный проверенный закрытый канал."
)


def refuse_public_transmission(*args, **kwargs):
    """Stop before any GitHub CLI call, upload or mutation of report status."""
    raise ReportError(BLOCK_REASON)


def enforce_local_only_feedback():
    """Install a process-local 0.9 transport block, including GUI's bound import.

    The legacy form's save(), local queue and attachment removal remain intact.
    This intentionally does not rewrite signed 0.8.4 files or global GitHub
    repository settings. Repeated calls are idempotent.
    """
    import bug_reports
    from ui import bug_report
    bug_reports.submit_report = refuse_public_transmission
    bug_report.submit_report = refuse_public_transmission
    return True
