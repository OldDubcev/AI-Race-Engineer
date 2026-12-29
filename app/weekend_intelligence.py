"""Practice priorities and bounded weekend observations, never setup permissions."""
from dataclasses import dataclass, replace
from setup_traffic import CLEAR
from statistics import median
from weekend_engineering import PRACTICE, SPRINT_QUALIFYING, weekend_key

LABELS = {
    "balance": "Баланс и управляемость",
    "race": "Гоночный темп и шины",
    "qualifying": "Подготовка быстрого круга",
    "combined": "Комбинированная подготовка",
}
# These are ARE priorities, not FIA practice rules or mandatory driver plans.
def practice_program(context, laps=()):
    stage = context.get("session_type")
    if stage not in PRACTICE:
        return None
    schedule = context.get("schedule", ())
    nominal = ("combined" if stage == 4 or any(s in SPRINT_QUALIFYING for s in schedule)
               else {1:"balance", 2:"race", 3:"qualifying"}[stage])
    # Only actual, consecutive comparable LIVE laps can override the default.
    # Estimate remaining laps from measured consumption, not a universal kg
    # threshold. A short run with low fuel is not proof of qualifying intent.
    from setup_corner_phases import matched_run
    try:
        clean = matched_run(tuple(laps)[-3:], live_observation=True, local_traffic=True)
    except (ValueError, TypeError):
        clean = ()
    mode = "unconfirmed"
    if clean and all(l.resources and l.resources.fuel_used_kg is not None
                     and l.resources.fuel_used_kg > .05 for l in clean):
        burn = median(l.resources.fuel_used_kg for l in clean)
        remaining = clean[-1].fuel_start_kg / burn
        if remaining >= 8:
            mode = "long_fuel"
        elif remaining <= 3:
            mode = "low_fuel"
    focus = {"long_fuel":"race", "low_fuel":"qualifying"}.get(mode,nominal)
    return PracticeProgram(stage,nominal,focus,mode)


@dataclass(frozen=True)
class PracticeProgram:
    stage: int
    nominal: str
    focus: str
    observed_run: str

    @property
    def label(self):
        return LABELS[self.focus]

    def diagnosis_order(self,d):
        # Corroborated actionable observations always outrank weak ones.
        tyre=d.code.startswith("tyre_")
        if self.focus=="race":
            preferred=tyre
        elif self.focus=="qualifying":
            preferred=not d.code.startswith("tyre_wear_")
        elif self.focus=="balance":
            preferred=not tyre
        else:
            preferred=True
        return (not bool(d.corroboration),not preferred,-len(d.evidence),d.first_bin,d.code)


@dataclass(frozen=True)
class PracticeNote:
    uid: str
    stage: int
    session_link: int
    setup_id: str
    code: str
    region_m: tuple
    support: int
    source_end: int | None = None
    effect: tuple = ()


class WeekendMemory:
    """Session-limited evidence cache; no disk, no cross-weekend matching.

    Prior sessions inform the current UI/context, not a new live diagnosis or
    a comparison of different car/track conditions. A rewind invalidates
    current-session notes, never earlier verified practice-session notes.
    """
    def __init__(self):
        self.key=None
        self.notes=[]

    def bind(self, profile, context, team):
        key=weekend_key(profile,context,team)
        if key != self.key:
            self.notes.clear()
            self.key=key

    def invalidate_session(self,uid,link=None):
        self.notes[:]=[n for n in self.notes if not
                      (n.uid==uid and (link is None or n.session_link==link))]

    def rewind(self,uid,link,retained_ends):
        # Notes from completed measurements strictly before the native target
        # remain valid. Unknown legacy ranges fail closed in this session.
        self.notes[:]=[n for n in self.notes if n.uid!=uid or
                       (link is not None and n.session_link!=link) or
                       n.source_end in retained_ends]

    def remember_effect(self,uid,context,setup_id,outcome):
        if (self.key is None or not context.get("session_link") or outcome.status!="observed"
                or not outcome.source_ranges):
            return
        m=outcome.parameter_effect
        effect=(outcome.pace_status,outcome.wear_status,
                m.parameter if m else None,m.status if m else None)
        note=PracticeNote(uid,context["session_type"],context["session_link"],setup_id,
            "effect:"+str(outcome.change_sequence),m.region_m if m else (),
            len(outcome.variant_laps),max(r[-1] for r in outcome.source_ranges),effect)
        self.notes[:]=[n for n in self.notes if (n.uid,n.session_link,n.code)!=(uid,note.session_link,note.code)]
        self.notes.append(note)
        del self.notes[:-24]

    def remember(self,uid,context,setup_id,code,region,support,*,source_end=None):
        if self.key is None or not context.get("session_link") or len(support)<3:
            return
        note=PracticeNote(uid,context["session_type"],context["session_link"],
                          setup_id,code,region,len(support),source_end)
        self.notes[:]=[n for n in self.notes if
                      (n.uid,n.session_link,n.setup_id,n.code,n.region_m)!=
                      (note.uid,note.session_link,note.setup_id,note.code,note.region_m)]
        self.notes.append(note)
        del self.notes[:-24]

    def previous(self,uid,context):
        stage=context.get("session_type")
        if self.key is None or stage not in (2,3):
            return ()
        return tuple(n for n in self.notes if n.stage<stage
                     and n.session_link!=context.get("session_link")
                     and (n.uid!=uid or n.session_link!=context.get("session_link")))


def race_resource_observation(laps):
    """Only repeatable measured axle wear asymmetry, no optimum invented."""
    if len(laps)!=3 or any(not l.eligible or l.resources is None or
                           l.resources.wear_delta_pp is None for l in laps):
        return None
    deltas=[l.resources.wear_delta_pp for l in laps]
    gaps=[(w[0]+w[1]-w[2]-w[3])/2 for w in deltas]
    # Conservative experimental trigger, compared within this stint only.
    if min(gaps)>=1.:
        return "rear_wear", "На этой серии задние шины изнашиваются заметно быстрее передних. Старайся плавнее открывать газ."
    if max(gaps)<=-1.:
        return "front_wear", "На этой серии передние шины изнашиваются заметно быстрее задних. Старайся не перегружать переднюю ось."
    return None


# D2–D4: bounded practice-cycle decisions; no game or audio writes.
@dataclass(frozen=True)
class DriverCheck:
    setup_id: str | None
    region: tuple
    opening_lap: int
    opening_sequence: int
    index: int
    baseline: tuple


def start_exit_check(laps,setup_id,region,events):
    """Freeze a measured baseline; only positive local acceleration samples."""
    if not events or not laps or not region:
        return None
    indices={int(e.distance_m//50) for e in events}
    if len(indices)!=1:
        return None
    index=next(iter(indices))
    # Prior event may be in traffic. Require the input itself to be measured;
    # compare later only on clearly observed free-track opportunities.
    support={e.lap for e in events}
    baseline=tuple(l for l in laps if l.lap in support)
    if len(baseline)<2:
        return None
    return DriverCheck(setup_id,region,laps[-1].lap,laps[-1].end_sequence,index,
                       tuple(l.lap for l in baseline))


def check_exit(check,laps):
    """Two fresh clear, positively measured acceleration opportunities.
    Missing event alone is never improvement; no mechanical cause inferred.
    """
    from live_setup_evaluation import _exit_pair
    selected=[l for l in laps if l.start_sequence>=check.opening_sequence
              and l.setup_id==check.setup_id]
    if len(selected)<2:
        return None
    selected=selected[-2:]
    blocked={"partial_start","partial_finish","distance_gap","distance_regression",
             "pit_or_non_flying","invalid_or_unknown","caution","caution_or_unknown",
             "damage_or_unknown","setup_missing_or_changed"}
    if selected[1].lap!=selected[0].lap+1 or any(blocked.intersection(l.exclusions) for l in selected):
        return None
    pairs=[_exit_pair(l,check.index) for l in selected]
    if any(p is None for p in pairs):
        return None
    a,b=pairs
    if (abs(a[0].speed_kph-b[0].speed_kph)>10 or abs(a[0].steer-b[0].steer)>.15
            or abs(a[0].throttle-b[0].throttle)>.15):
        return None
    count=sum(p[2] for p in pairs)
    text=(f"На свободной трассе повторный сброс газа зафиксирован на {count} из двух проверенных кругов. "
          +("Сброс не повторился. Продолжай в том же ритме." if not count else
            "Причину ещё проверяем; не меняем сетап только по этому признаку."))
    return text,tuple(selected),tuple((l.lap,round(p[1].distance_m,1),round(p[1].speed_kph,1),
        (("throttle_drop",round(p[0].throttle-p[1].throttle,3)),),CLEAR)
        for l,p in zip(selected,pairs))


def selected_invitation(state):
    """AI selection/fallback must be a still-qualified exact trial."""
    from setup_recommendation_gate import directional_evidence
    if (state.analysis_disposition in ("pending","inspect","insufficient")
            or state.effect and state.effect.status=="collecting"
            or state.advice is not None and state.advice.kind=="result"):
        return None
    choices=(state.selected_trial,) if state.analysis_disposition=="directional_trial" else (
        *state.trial_options,state.ai_advice,state.advice)
    for a in choices:
        if (a is not None and a.owner==state.owner and a.setup_id==state.setup_id
                and a.kind=="test" and directional_evidence(a.candidate)
                and a.candidate.live_owner==state.owner and a.candidate.setup_id==state.setup_id
                and a.parameter==a.candidate.parameter and a.direction==a.candidate.direction):
            return a
    return None


def box_invitation(a):
    """Directional, never numerical before existing attested garage gate."""
    from setup_knowledge import CONTROLS
    title=CONTROLS[a.parameter].title.lower()
    verb="увеличение" if a.direction=="increase" else "уменьшение"
    location=getattr(a,"location",None)
    where=location.text if location else "Точное место не подтверждено."
    rationale=(a.detail or a.candidate.rationale).strip()
    if len(rationale)>160:
        rationale=a.candidate.rationale[:155].rstrip()+"."
    text=(f"{where} {rationale} В конце круга вернись в боксы. "
          f"Проверим {verb} настройки «{title}», если она доступна. "
          "Затем три сопоставимых круга.")
    if len(text)>400:
        text=(f"{where} В конце круга вернись в боксы. Проверим {verb} настройки «{title}», "
              "если она доступна. Затем три сопоставимых круга.")
    return replace(a,code=a.code+":box:"+a.parameter+":"+a.direction,
                   text=text,evidence=a.evidence+("practice_box_invitation",))


def plan_status(state):
    if getattr(state,"practice_review",None) is not None:
        return "ИИ сравнивает измеренные гипотезы; продолжай текущий выезд без изменений."
    p=getattr(state,"practice_plan",None)
    if p is not None:
        from setup_knowledge import CONTROLS
        name=CONTROLS[p.hypothesis.parameter].title
        progress={"baseline":"Контрольный выезд: три зачётных круга без изменений.",
                  "box":"Вызов в боксы: один проверочный шаг, затем три зачётных круга.",
                  "trial":"Проверка варианта: собираем сопоставимые зачётные круги.",
                  "result":"Проверка завершена: "+p.result}[p.stage]
        origin=("ИИ: выбран проверочный тест. " if "practice_model_v3" in p.review_evidence else
                "Без ИИ: проверка по измеренным правилам. " if "practice_rule_fallback" in p.review_evidence else "")
        return f"Эксперимент · {name}. {origin}{progress}"
    if state.effect and state.effect.status=="collecting":
        return "Проверка нового сетапа: три сопоставимых круга."
    if getattr(state,"practice_results",()):
        return "Последний эксперимент: "+state.practice_results[-1].text
    if state.analysis_disposition=="pending":
        return "Проверяем инженерные гипотезы; продолжай текущую серию."
    if state.analysis_disposition in ("inspect","insufficient"):
        return "Проверка альтернативной причины без изменения настроек."
    if selected_invitation(state):
        return "Готов проверочный эксперимент: один параметр, три сопоставимых круга."
    if state.effect and state.effect.status=="observed":
        return "Эффект измерен: оцениваем показатели и компромиссы."
    focus=getattr(state.program,"focus",None)
    return {"balance":"Баланс: стабильные точки торможения и прохождение поворотов.",
            "race":"Гоночная серия: темп, расход топлива, состояние шин.",
            "qualifying":"Быстрые круги: повторяемость торможений и выходов.",
            "combined":"Комбинированная серия: приоритет повторяемых проблем."}.get(focus,"")


def local_pace_gap(laps, *, descriptive=False):
    """Measured elapsed-time delta across the same local distance window.

    Compare the two most recent consecutive laps only, with same setup,
    measured start/end coordinates and clear surrounding traffic by default.
    Descriptive mode allows confounders, not a causal inference. Never
    extrapolate a whole-lap delta or say a setup caused the time difference.
    """
    from setup_corner_phases import _valid, _adjacent, classify_lap_phases
    from live_setup_evaluation import _paired_conditions
    from setup_traffic import event_state
    if len(laps)<2:
        return None
    a,b=laps[-2:]
    deny={"partial_start","partial_finish","distance_gap","distance_regression",
          "pit_or_non_flying","invalid_or_unknown","caution","caution_or_unknown",
          "damage_or_unknown","setup_missing_or_changed","setup_changed"}
    if descriptive:
        # Whole-lap sensor gaps and unverified conditions need not erase
        # independently measured local times; actual setup changes still veto.
        deny-= {"distance_gap","damage_or_unknown","setup_missing_or_changed"}
    if (a.setup_id!=b.setup_id or (not descriptive and
            (a.setup_id is None or a.conditions is None or b.conditions is None))
            or a.context!=b.context or a.weather!=b.weather or a.compound!=b.compound
            or not a.lap_time_ms or not b.lap_time_ms or b.lap!=a.lap+1
            or (a.profile_id,a.recording_id,a.session_uid,a.player_index)!=(b.profile_id,b.recording_id,b.session_uid,b.player_index)
            or a.end_sequence>b.start_sequence or any(deny.intersection(l.exclusions) for l in (a,b))
            or (not descriptive and not _paired_conditions((a,),(b,),regional=True))):
        return None
    am={p.bin_index:p for p in a.samples if _valid(p,a)}
    bm={p.bin_index:p for p in b.samples if _valid(p,b)}
    phases={p.bin_index:p.phase for w in classify_lap_phases(b).windows for p in w.points}
    possible=[]
    for i in sorted(set(am)&set(bm)):
        ids=range(i,i+4)
        if any(j not in am or j not in bm for j in ids):
            continue
        x,y=[am[j] for j in ids],[bm[j] for j in ids]
        if not all(_adjacent(z[j],z[j+1]) for z in (x,y) for j in range(3)):
            continue
        if not descriptive and any(event_state(l.traffic_bins,j,radius=1)!=CLEAR for l in (a,b) for j in ids):
            continue
        mismatch=[abs(x[j].distance_m-y[j].distance_m) for j in (0,3)]
        if max(mismatch)>8:
            continue
        # Conservative boundary mismatch bound based on minimum measured speed.
        min_mps=min(p.speed_kph for p in x+y)/3.6
        if min_mps<15:
            continue
        old=x[-1].game_seconds-x[0].game_seconds
        new=y[-1].game_seconds-y[0].game_seconds
        delta=new-old
        if delta<=.15+sum(mismatch)/min_mps or delta>3:
            continue
        phase=phases.get(i+1) or phases.get(i+2)
        if not phase and not descriptive:
            continue
        possible.append((delta,(i*50,(i+4)*50),phase,old,new,a,b))
    return max(possible,key=lambda p:p[0]) if possible else None
