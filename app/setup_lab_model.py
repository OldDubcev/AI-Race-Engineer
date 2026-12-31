"""Presentation-only SETUP LAB model. No IO, no advice, no fake garage edits."""
from dataclasses import dataclass, replace
import math
from setup_telemetry import FIELDS, configuration_id
from weekend_engineering import from_live_weekend

GROUPS = (
    ("Аэродинамика", (("front_wing","Переднее антикрыло",""),("rear_wing","Заднее антикрыло",""))),
    ("Трансмиссия", (("on_throttle_diff","Дифференциал под газом","%"),("off_throttle_diff","Дифференциал без газа","%"))),
    ("Геометрия подвески", (("front_camber","Передний развал","°"),("rear_camber","Задний развал","°"),("front_toe","Переднее схождение","°"),("rear_toe","Заднее схождение","°"))),
    ("Подвеска", (("front_suspension","Передняя подвеска",""),("rear_suspension","Задняя подвеска",""),("front_anti_roll_bar","Передний стабилизатор",""),("rear_anti_roll_bar","Задний стабилизатор",""),("front_ride_height","Передний клиренс",""),("rear_ride_height","Задний клиренс",""))),
    ("Тормоза", (("brake_pressure","Давление","%"),("front_brake_bias","Передний баланс","%"))),
    ("Шины", (("front_left_pressure","Передняя левая"," psi"),("front_right_pressure","Передняя правая"," psi"),("rear_left_pressure","Задняя левая"," psi"),("rear_right_pressure","Задняя правая"," psi"))),
)
PARAMETERS = {k:(label,unit) for _,rows in GROUPS for k,label,unit in rows}
MAX_LIVE_VERSIONS = 128


def format_value(key, value):
    if type(value) not in (int,float) or not math.isfinite(value):
        return "—"
    unit=PARAMETERS[key][1]
    return (f"{value:.2f}" if key.endswith(("camber","toe")) else
            f"{value:.1f}" if unit==" psi" else f"{value:g}")+unit


def format_session_time(seconds):
    """Elapsed game time in minutes:seconds, without rounding into the future."""
    if type(seconds) not in (int,float) or not math.isfinite(seconds) or seconds<0:
        return "—"
    minutes,seconds=divmod(int(seconds),60)
    return f"{minutes:02d}:{seconds:02d}"


def changes(before, after):
    if not before or not after:
        return ()
    return tuple((k,before[k],after[k]) for k in FIELDS
                 if k in before and k in after and before[k]!=after[k])


def practice_display(state, *, context_stage=None, simulation=False):
    """Presentation from a fresh, already authorized LIVE worker snapshot.

    Completed is the number of processed lap observations of this setup,
    not the number of clean or comparable laps. A missing advice is not
    evidence of a good setup. Never reuse old advice or imply permission.
    """
    if simulation:
        return ("Симуляция · LIVE-анализ сетапа выключен", "", "")
    if context_stage is not None and context_stage not in (1, 2, 3, 4):
        if state is not None and getattr(state,"briefing",""):
            return ("Инженер · подготовка к квалификации", "", state.briefing)
        return ("Инженер · аналитика сетапа только в практике",
                "Радио текущей сессии — в LIVE ANALYTICS.", "")
    if state is None:
        return ("Инженер · ожидание свежих данных практики",
                "Анализ начнётся автоматически с поступлением телеметрии.", "")
    program = state.program
    from weekend_intelligence import LABELS,STAGE_NAMES
    focus = "Инженер · " + ((STAGE_NAMES.get(program.stage,"Практика")+" · "+program.label)
                            if program else "Сбор телеметрии")
    if program and program.focus!=program.nominal:
        focus+=" · Выезд: "+LABELS[program.focus]
    progress = (f"Обработано кругов практики: {getattr(state,'practice_completed',state.completed)}. "
                f"С текущим сетапом: {state.completed}.")
    profile=getattr(state,"track_profile",None)
    if profile:
        kind=("игровые ориентиры сопоставлены по UDP" if profile["source"]=="game_recorded"
              else "ориентиры FIA · номера только при совпадении локальных замеров")
        progress+=f"\nТрасса: {profile['circuit']} · {profile['turns']} пов. · {kind}."
    if program:
        progress+="\n"+program.objective
    if state.analysis_summary:
        progress += "\n"+state.analysis_summary
    if state.ai_activity:
        progress += "\n"+state.ai_activity
    from weekend_intelligence import plan_status
    plan=plan_status(state)
    if plan:
        progress += "\n"+plan
    if program and program.focus != program.nominal:
        why = {"long_fuel": "по измеренному расходу и запасу топлива",
               "low_fuel": "по измеренному малому запасу топлива"}.get(program.observed_run)
        if why:
            progress += " Фокус изменён для текущего выезда " + why + "; цель практики сохранена."
    if state.previous_notes:
        effects=sum(bool(n.effect) for n in state.previous_notes)
        progress += f" Из предыдущих практик: {len(state.previous_notes)} наблюдений."
        if effects:
            progress += f" Измеренных эффектов сетапа: {effects}."
    previous=getattr(state,"previous_experiments",())
    prior_laps=getattr(state,"previous_laps",())
    if previous or prior_laps:
        from setup_knowledge import CONTROLS
        stages=sorted({n.stage for n in (*previous,*prior_laps)})
        progress+="\nПамять уик-энда: "+", ".join(STAGE_NAMES.get(stage,"Практика") for stage in stages)+"."
        if prior_laps:
            progress+=f" Замеренных кругов: {len(prior_laps)}."
        if previous:
            completed=sum(n.status=="result" and n.confirmed_after is not None for n in previous)
            pending=sum(n.status!="result" or n.outcome in ("inconclusive","compromise","not_tested","local_only") for n in previous)
            progress+=f" Проверок с подтверждённым изменением: {completed}; нерешённых вопросов: {pending}."
            n=previous[-1]
            progress+=" Последний вопрос: "+CONTROLS[n.parameter].title.lower()+". "+(
                n.detail if n.status=="result" else "Эффект не установлен.")
        progress+=" Ревизия машины между сессиями не подтверждена; новое сравнение требует свежих данных."
    if state.advice:
        advice = state.advice.text
        if "local_ai_selection" in state.advice.evidence:
            advice += " (Следующую проверку выбрал локальный ИИ.)"
    elif state.effect is None:
        advice = "Собираем данные. Сообщим, когда появится подтверждённое наблюдение."
    else:
        advice = ""
    extra=getattr(state,"ai_advice",None)
    if extra is not None and extra.text!=advice:
        advice="\n".join(x for x in (advice,extra.text) if x)
    if state.effect is not None:
        advice = "\n".join(x for x in (advice, state.effect.summary) if x)
    if getattr(state,"briefing","") and state.briefing not in advice:
        advice="\n".join(x for x in (advice,state.briefing) if x)
    return focus, progress, advice


@dataclass(frozen=True)
class ObservedSetup:
    number: int  # unique configuration number in this live timeline, not occurrence count
    game_seconds: float
    values: tuple
    changed: tuple
    stage: str

    def as_dict(self):
        return dict(self.values)

    @property
    def configuration_id(self):
        return configuration_id(self.as_dict())


class SetupLabModel:
    def __init__(self):
        self.reset()

    def reset(self):
        self.owner=None
        self.view=None
        self.versions=[]
        self._configuration_numbers={}
        self.counter=0
        self._rewind_seen=0
        self._configuration_first_seen={}
        self.highlight_until=0.0
        self.last_changes=()
        self.simulation=False
        self.setup_pending=False
        self.weekend_key=None

    def offline(self):
        self.view=None
        self.setup_pending=False

    def update(self, snapshot, *, profile_id, source, now, simulation=False):
        """Track observed snapshots even with another screen selected.

        Missing data never becomes a change. Source/generation/profile
        boundaries discard live comparison state; the native timeline epoch
        survives rewind/SCAR, and only abandoned observations are removed.
        A disconnected unchanged owner shows its last observation as historical.
        """
        uid=getattr(snapshot,"session_uid",None)
        idx=getattr(snapshot,"player_car_index",None)
        epoch=getattr(snapshot,"setup_timeline_epoch",None)
        if epoch is None:
            epoch=getattr(snapshot,"generation",None)
        owner=(profile_id,source,uid,idx,epoch,bool(simulation))
        if self.owner != owner:
            self.reset()
            self.owner=owner
        self.simulation=bool(simulation)
        rewinds=getattr(snapshot,"setup_rewinds",())
        pending=[(ordinal,target) for ordinal,target in rewinds if ordinal>self._rewind_seen]
        if pending and pending[0][0]!=self._rewind_seen+1:
            # Bounded event history overflow: surviving branch is unknown.
            self.versions.clear()
            self._configuration_numbers.clear()
            self._configuration_first_seen.clear()
            self.last_changes=()
            self.highlight_until=0.0
            self.counter+=1
        for ordinal,target in pending:
            self._rewind(target)
            self._rewind_seen=ordinal
        self.view=from_live_weekend(snapshot,profile_id=profile_id)
        self.setup_pending=bool(getattr(snapshot,"setup_pending",False))
        if self.view and self.view.key is not None:
            self.weekend_key=self.view.key
        if not self.view or not self.view.setup:
            return
        data=self.view.setup
        signature=tuple((k,data[k]) for k in FIELDS)
        if self.versions and self.versions[-1].values==signature:
            return
        before=self.versions[-1].as_dict() if self.versions else None
        diff=changes(before,data)
        self.counter+=1
        identity=configuration_id(data)
        number=self._configuration_numbers.setdefault(identity,len(self._configuration_numbers)+1)
        self._configuration_first_seen.setdefault(identity,self.view.setup_metadata["session_time"])
        self.versions.append(ObservedSetup(number,
            self.view.setup_metadata["session_time"],signature,diff,self.view.stage))
        if len(self.versions)>MAX_LIVE_VERSIONS:
            del self.versions[:-MAX_LIVE_VERSIONS]
        self.last_changes=diff
        self.highlight_until=now+5.0 if diff else 0.0

    def _rewind(self, target):
        # Match RAW Replay: observations at the target are re-observed,
        # not assumed to survive. Keep stable numbers for surviving IDs.
        self.versions[:] = [v for v in self.versions if v.game_seconds < target]
        self._configuration_first_seen = {
            k:t for k,t in self._configuration_first_seen.items() if t < target}
        self._configuration_numbers = {
            k:i for i,k in enumerate(self._configuration_first_seen,start=1)}
        self.versions[:] = [replace(v,number=self._configuration_numbers[v.configuration_id])
                            for v in self.versions]
        self.last_changes=()
        self.highlight_until=0.0
        self.counter+=1

    def current(self):
        if self.view is not None and self.view.setup is not None:
            return "live",self.view.setup
        if self.versions:
            return ("pending" if self.setup_pending else "historical"),self.versions[-1].as_dict()
        return "unknown",{}

def comparison_options(versions, histories, *, simulation=False, live_weekend_key=None):
    """Deduplicate by full values, keeping LIVE numbers local to its timeline.

    Archive-only entries have a separate, contiguous numbering for the
    currently loaded archives. Real matching archive/live values use the
    live number; simulated values must never be merged with real ones.
    No display operation assigns or changes a live number.
    """
    groups={}
    def add(values,key,seam,source,number=None):
        group=(source,configuration_id(values))
        if group not in groups:
            groups[group]=[values,key,seam,number]
            return
        row=groups[group]
        if number is not None:
            row[1]=key
        elif row[3] is None and row[1]!=key:
            row[1]=None
        row[2]=row[2] or seam
        if number is not None:
            row[3]=number
    for v in versions:
        add(v.as_dict(),live_weekend_key,False,"simulation" if simulation else "real",v.number)
    for history in histories:
        for v in history.versions:
            add(v.setup.as_dict(),v.weekend_key,v.break_before,"real")
    archive,live=[],[]
    for group,(values,key,seam,number) in groups.items():
        if number is None:
            title=f"Архив · SETUP №{len(archive)+1}"
            archive.append((title,values,key,seam,group,False))
        else:
            source="СИМУЛЯЦИЯ" if group[0]=="simulation" else "Текущий заезд"
            title=f"SETUP №{number} · {source}"
            live.append((number,(title,values,key,seam,group,True)))
    # Keep the existing default selection of the last two entries useful:
    # current configurations appear after archives and in numeric order.
    return tuple(archive+[option for _,option in sorted(live,key=lambda x:x[0])])


def stage_labels(schedule):
    """Sprint name only for a distinct race bracketed by the qualifying stages."""
    from weekend_engineering import SPRINT_QUALIFYING, QUALIFYING, RACE
    names={1:"FP1",2:"FP2",3:"FP3",4:"FP",5:"Q1",6:"Q2",7:"Q3",8:"Q",9:"OSQ",
           10:"SQ1",11:"SQ2",12:"SQ3",13:"SQ",14:"SOSQ",15:"RACE",16:"R2",17:"R3"}
    labels=[names.get(s,"?") for s in schedule]
    sq=[i for i,s in enumerate(schedule) if s in SPRINT_QUALIFYING]
    q=[i for i,s in enumerate(schedule) if s in QUALIFYING]
    races=[i for i,s in enumerate(schedule) if s in RACE]
    if sq and q and len(races)==2 and max(sq)<races[0]<min(q)<=max(q)<races[1]:
        if schedule[races[0]]!=schedule[races[1]]:
            labels[races[0]],labels[races[1]]="SPRINT","RACE"
    return tuple(labels)
