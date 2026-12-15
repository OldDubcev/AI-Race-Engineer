"""Read-only adapter connecting measured Replay analytics with the ARE 0.9 panel registry.

This is a headless integration boundary, NOT a Tk renderer. Callers must
supply a retained replay.load(path, clean=True) timeline after enforcing
recording ownership. Heavy computation must run on a worker; no sqlite, Tk,
network, profiles or subprocesses are accessed by this module.
"""
from lap_analytics import completed_laps, pace_summary, pace_trend
from lap_comparison import LapComparisonError, compare_two_laps
from ui.layout_contract import panels_for


def build_overview(rows, selected_laps=None, window=3):
    """Produce sourced, optional presentation data without fabricating readings.

    A single valid completed lap enables the pace panel. Two are required
    to enable the comparison panel. No current session/tyre capabilities
    are inferred from completed-lap timestamps.
    """
    if selected_laps is not None and (
            not isinstance(selected_laps, (tuple, list))
            or len(selected_laps) != 2):
        raise ValueError("Для сравнения требуются два номера круга")
    laps = completed_laps(rows)
    capabilities = []
    if laps:
        capabilities.append("measured-laps")
    if len(laps) > 1:
        capabilities.append("two-completed-laps")

    summary = pace_summary(laps)
    trend = pace_trend(laps, window=window)
    comparison = None
    comparison_error = None
    if selected_laps is not None:
        if len(laps) < 2:
            comparison_error = "Недостаточно завершённых кругов для сравнения"
        else:
            try:
                comparison = compare_two_laps(rows, *selected_laps)
            except LapComparisonError as exc:
                comparison_error = str(exc)

    return {
        "source": "retained-replay",
        "lap_count": len(laps),
        "panel_keys": tuple(panel.key for panel in
                            panels_for("overview", capabilities)),
        "pace": summary,
        "trend": trend,
        "comparison": comparison,
        "comparison_error": comparison_error,
        "availability": "ready" if laps else "unavailable",
        "note": "Сравнение времени в пределах одной очищенной записи; "
                "нет выравнивания телеметрии по дистанции.",
    }
