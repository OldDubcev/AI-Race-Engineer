"""Private, read-only behavioral telemetry for the accelerated LIVE harness.

All rows describe the recorded or simulated path, not how the pilot would
have reacted to different radio. No profile/session names or raw packets are
serialized. Reports stay local; do not commit generated reports to GitHub.
"""
from collections import Counter
import math
from statistics import median


def number(value, digits=3):
    return round(value, digits) if type(value) in (float, int) and math.isfinite(value) else None


def fresh(acc, channel, now):
    age = now - acc.data_at.get(channel, float("-inf"))
    return acc.data.get(channel) if 0 <= age < acc.field_ttl else None


def resource_context(acc, core, t):
    laps = core.collector.laps if core.collector is not None else ()
    # Only actual past measured consumption; missing data is not zero fuel.
    burn = [r.fuel_used_kg for l in laps[-3:] if (r := l.resources) is not None
            and number(r.fuel_used_kg) is not None and r.fuel_used_kg > .05]
    times = [l.lap_time_ms for l in laps[-3:] if l.lap_time_ms and not
             {"partial_start", "partial_finish", "pit_or_non_flying", "invalid_or_unknown"}
             .intersection(l.exclusions)]
    fuel = number(fresh(acc, "fuel", t))
    used = median(burn) if burn else None
    weekend = fresh(acc, "weekend", t) or {}
    task=getattr(core,"stint",None)
    task=task.task if task else None
    return {"stint_task": task.phase if task else None,
            "stint_measurements": task.measurements if task else None,
            "fuel_kg": fuel, "measured_burn_kg_per_lap": number(used),
            "estimated_laps_at_current_burn": number(fuel / used) if fuel is not None and used else None,
            "measured_lap_seconds": number(median(times) / 1000) if times else None,
            "time_left_s": number(weekend.get("time_left_s")),
            "lap": fresh(acc, "lap", t), "lap_distance_m": number(fresh(acc, "lap_distance", t), 1),
            "pit_status": fresh(acc, "pit_status", t), "driver_status": fresh(acc, "driver_status", t)}


def lap_record(lap):
    r = lap.resources
    return {"lap": lap.lap, "start_sequence": lap.start_sequence, "end_sequence": lap.end_sequence,
            "time_ms": lap.lap_time_ms, "coverage": number(lap.coverage),
            "game_completed": lap.game_completed, "game_valid": lap.game_valid,
            "strict_eligible": lap.eligible, "exclusions": list(lap.exclusions),
            "traffic_bins": dict(Counter(v for _, v in lap.traffic_bins)),
            "local_traffic_bins": dict(Counter(v for _, v in lap.local_traffic_bins)),
            "fuel_start_kg": number(lap.fuel_start_kg),
            "fuel_end_kg": number(r.end.fuel) if r else None,
            "fuel_used_kg": number(r.fuel_used_kg) if r else None,
            "wear_delta_pp": [number(v) for v in r.wear_delta_pp] if r and r.wear_delta_pp else None,
            "conditions_verified": lap.conditions is not None}


def hypothesis_record(h):
    return {"parameter": h.parameter, "status": h.status, "signal": h.signal,
            "metric": h.primary_metric, "region_m": list(h.region_m),
            "symptom_laps": list(h.symptom_laps), "fine_support": list(h.fine_support),
            "rationale": h.rationale}


def plan_record(plan):
    if plan is None:
        return None
    return {"tag": plan.tag, "stage": plan.stage, "hypothesis": hypothesis_record(plan.hypothesis),
            "baseline_laps": [l.lap for l in plan.baseline], "completed": plan.completed,
            "confirmed": plan.confirmed, "outcome": plan.outcome, "result": plan.result,
            "probe": {"before": plan.probe.before, "after": plan.probe.after}
            if plan.probe else None, "model": "practice_model_v3" in plan.review_evidence,
            "alternative": plan.review_alternative, "evidence": list(plan.review_evidence)}


MAX_TRACE_EVENTS = 100_000


class BehaviorTrace:
    """Chronological audit points, not behavioral assertions or ground truth."""
    def __init__(self):
        self.events = []
        self._raw_lap = None
        self._raw_invalid = self._raw_pit = None
        self._raw_distance = None
        self.raw_boundaries = []

    def emit(self, event, t, **data):
        if len(self.events) >= MAX_TRACE_EVENTS:
            raise ValueError("Behavior audit event limit exceeded; refusing an incomplete report")
        self.events.append(dict(event=event, t=round(t, 3), **data))

    def observe_lapdata(self, data, t, game):
        """Raw game lap transitions independently of engineering eligibility.

        Rewinds may repeat boundaries; never count repeated attempts as
        distinct completed laps or silently merge abandoned paths.
        """
        lap = data.get("lap")
        if type(lap) is not int or lap < 1:
            return
        if self._raw_lap is not None and lap != self._raw_lap:
            row = dict(t=round(t, 3), game_s=number(game), before=self._raw_lap, after=lap,
                       consecutive_forward=lap == self._raw_lap + 1,
                       game_last_lap_time_ms=data.get("lastlap"),
                       observed_invalid=self._raw_invalid, observed_pit=self._raw_pit,
                       max_observed_distance_m=number(self._raw_distance, 1))
            self.raw_boundaries.append(row)
            self.emit("game_lap_boundary", t, **{k: v for k, v in row.items() if k != "t"})
            self._raw_invalid = self._raw_pit = None
            self._raw_distance = None
        self._raw_lap = lap
        invalid, pit, distance = data.get("lap_invalid"), data.get("pit_status"), data.get("lap_distance")
        if type(invalid) is int:
            self._raw_invalid = bool(self._raw_invalid or invalid != 0)
        if type(pit) is int:
            self._raw_pit = bool(self._raw_pit or pit != 0)
        if number(distance) is not None:
            self._raw_distance = distance if self._raw_distance is None else max(self._raw_distance, distance)

    def radio(self, entry, acc, core, t):
        p = core.practice_cycle.plan
        self.emit("radio", t, sequence=entry.sequence, code=entry.code, text=entry.text,
                  evidence=list(entry.evidence), measurements=list(entry.measurements),
                  context=resource_context(acc, core, t), plan=plan_record(p))

    def summary(self, messages, original, transitions):
        def stats(rows):
            check = [r for r in rows if r["code"] == "SETUP_CHECK"]
            return {"radio_entries": len(rows), "setup_entries": len(check),
                    "exact_text_repeats": sum(n - 1 for n in Counter(r["text"] for r in check).values()),
                    "box_experiment_messages": sum(
                        "practice_box_invitation" in r["evidence"] or
                        ("practice_experiment" in r["evidence"] and "box" in r["evidence"]
                         and "вернись в боксы" in r["text"].lower()) for r in rows),
                    "fuel_warning_messages": sum(r["code"] in ("FUEL_DEFICIT", "PRACTICE_FUEL_BOX") or "fuel_box" in r["evidence"] for r in rows),
                    "planned_stint_returns": sum("practice_stint_box" in r["evidence"] for r in rows),
                    "control_baseline_returns": sum("practice_experiment" in r["evidence"] and "baseline" in r["evidence"]
                        and "вернись в боксы" in r["text"].lower() for r in rows),
                    "numeric_experiment_messages": sum("practice_experiment" in r["evidence"]
                        and "было " in r["text"].lower() and "попробуй " in r["text"].lower() for r in rows)}
        return {"source_journal": stats(original), "replayed_journal": stats(messages),
                "game_forward_boundary_attempts": sum(r["consecutive_forward"] for r in self.raw_boundaries),
                "plan_box_transitions": sum(r["stage"] == "box" for r in transitions),
                "plan_confirmed_transitions": sum(bool(r["confirmed"]) for r in transitions),
                "effect_claim_limit": "Fixed recording: new commands were not executed by the driver; no counterfactual setup effect can be measured.",
                "acceptance": "NOT_EVALUATED: counters and chronology are evidence for review, not proof of useful behavior."}
