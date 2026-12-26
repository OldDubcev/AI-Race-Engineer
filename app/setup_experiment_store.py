"""Versioned, profile-owned experiment recipes; never persist unverified metrics.

The registry owns the transaction. A recipe contains only source identities,
exact ranges and declared driver context. Reading it never establishes that
a recording or a previous result is still valid: recompute on verified Replay.
"""
from dataclasses import asdict, replace
import hashlib
import json
import re
import uuid

from setup_ab_experiment import (ExperimentContext, ExperimentRecipe, LapRef,
                                 METHOD, MIN_LAPS, MAX_LAPS, OBJECTIVES)

FORMAT = "are-setup-experiment-v1"
MAX_EXPERIMENTS = 32
MAX_RECIPE_BYTES = 8192


def _uuid(value):
    if not isinstance(value,str) or str(uuid.UUID(value)) != value:
        raise ValueError("Invalid experiment UUID")
    return value


def _validate(recipe, owner):
    c=recipe.context
    if (_uuid(c.profile_id)!=_uuid(owner) or not isinstance(c.car_revision,str)
            or not 1<=len(c.car_revision.strip())<=80 or len(c.car_revision)>80
            or any(ord(ch)<32 for ch in c.car_revision)
            or c.objective not in OBJECTIVES or c.conditions_confirmed is not True
            or type(c.cross_session_confirmed) is not bool):
        raise ValueError("Invalid experiment context")
    if not MIN_LAPS<=len(recipe.baseline)==len(recipe.variant)<=MAX_LAPS:
        raise ValueError("Invalid experiment lap count")
    for series in (recipe.baseline,recipe.variant):
        for r in series:
            _uuid(r.recording_id)
            if (not isinstance(r.session_uid,str) or not re.fullmatch(r"[0-9a-f]{16}",r.session_uid)
                    or int(r.session_uid,16)==0 or type(r.player_index) is not int
                    or not 0<=r.player_index<24 or type(r.lap) is not int or not 1<=r.lap<=255
                    or type(r.start_sequence) is not int or type(r.end_sequence) is not int
                    or not 1<=r.start_sequence<r.end_sequence<=2**63-1):
                raise ValueError("Invalid experiment lap reference")
        first=series[0]
        if any((r.recording_id,r.session_uid,r.player_index)!=
               (first.recording_id,first.session_uid,first.player_index) for r in series):
            raise ValueError("Mixed experiment series")
        if any(a.end_sequence!=b.start_sequence or a.lap+1!=b.lap
               for a,b in zip(series,series[1:])):
            raise ValueError("Nonconsecutive experiment series")
    a,b=recipe.baseline,recipe.variant
    if a[0].recording_id==b[0].recording_id:
        if (a[0].session_uid!=b[0].session_uid or a[0].player_index!=b[0].player_index
                or a[-1].end_sequence>=b[0].start_sequence):
            raise ValueError("Overlapping or unordered experiment")
    elif c.cross_session_confirmed is not True:
        raise ValueError("Cross-recording confirmation required")
    return recipe


def encode(recipe, owner):
    _validate(recipe,owner)
    body={"format":FORMAT,"method":METHOD,"recipe":asdict(recipe)}
    # JSON normalizes immutable tuples into arrays.
    raw=json.dumps(body,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False)
    if len(raw.encode("utf-8"))>MAX_RECIPE_BYTES:
        raise ValueError("Experiment recipe too large")
    return raw


def decode(raw,owner):
    if not isinstance(raw,str) or len(raw.encode("utf-8"))>MAX_RECIPE_BYTES:
        raise ValueError("Invalid experiment payload")
    try:
        p=json.loads(raw)
        if set(p)!={"format","method","recipe"} or p["format"]!=FORMAT or p["method"]!=METHOD:
            raise ValueError("Unknown experiment version")
        r=p["recipe"]
        if set(r)!={"context","baseline","variant"}:
            raise ValueError("Invalid experiment fields")
        if (not isinstance(r["baseline"],list) or not isinstance(r["variant"],list)
                or not MIN_LAPS<=len(r["baseline"])==len(r["variant"])<=MAX_LAPS):
            raise ValueError("Invalid experiment ranges")
        recipe=ExperimentRecipe(ExperimentContext(**r["context"]),
            tuple(LapRef(**v) for v in r["baseline"]),tuple(LapRef(**v) for v in r["variant"]))
        return _validate(recipe,owner)
    except (TypeError,KeyError,AttributeError,OverflowError) as exc:
        raise ValueError("Invalid experiment payload") from exc


def identity(raw):
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def sources_match(recipe, rows):
    """Rows: registered session ID, owner, path, game UID, format, player."""
    lookup={r[0]:r for r in rows}
    for ref in recipe.baseline+recipe.variant:
        row=lookup.get(ref.recording_id)
        if (row is None or row[1]!=recipe.context.profile_id
                or row[3]!=ref.session_uid or row[4]!=2026 or row[5]!=ref.player_index):
            raise ValueError("Experiment source isn't a registered owned recording")


def remap(recipe, owner, recording_map):
    """Copy import uses newly allocated owner/session UUIDs, not original IDs."""
    def refs(series):
        return tuple(replace(r,recording_id=recording_map[r.recording_id]) for r in series)
    try:
        return _validate(ExperimentRecipe(replace(recipe.context,profile_id=owner),
            refs(recipe.baseline),refs(recipe.variant)),owner)
    except KeyError as exc:
        raise ValueError("Experiment source missing from archive") from exc


def insert(db, owner, recipe, created_at):
    """Use caller's transaction, including import/restore rollback."""
    raw=encode(recipe,owner)
    rows=db.execute("SELECT session_id,profile_id,recording_path,game_session_uid,"
                    "packet_format,player_car_index FROM sessions WHERE profile_id=?",(owner,)).fetchall()
    sources_match(recipe,rows)
    key=identity(raw)
    if db.execute("SELECT 1 FROM setup_experiments WHERE profile_id=? AND recipe_id=?",
                  (owner,key)).fetchone():
        return key
    if db.execute("SELECT count(*) FROM setup_experiments WHERE profile_id=?",
                  (owner,)).fetchone()[0]>=MAX_EXPERIMENTS:
        raise ValueError("Experiment limit reached")
    db.execute("INSERT INTO setup_experiments VALUES (?,?,?,?)",(owner,key,raw,created_at))
    return key


def read(db,owner):
    rows=db.execute("SELECT recipe_id,payload,created_at FROM setup_experiments "
                    "WHERE profile_id=? ORDER BY created_at,rowid",(owner,)).fetchall()
    if len(rows)>MAX_EXPERIMENTS:
        raise ValueError("Experiment limit exceeded")
    result=[]
    sources=db.execute("SELECT session_id,profile_id,recording_path,game_session_uid,"
                       "packet_format,player_car_index FROM sessions WHERE profile_id=?",(owner,)).fetchall()
    for key,raw,created in rows:
        recipe=decode(raw,owner)
        if key!=identity(encode(recipe,owner)):
            raise ValueError("Experiment identity mismatch")
        sources_match(recipe,sources)
        result.append((key,recipe,created))
    return tuple(result)


class ExperimentRepository:
    """Additive extension over the existing registry; no baseline mutation.

    A soft-deleted identity retains its recipes, inaccessible until the same
    UUID is restored by the original profile lifecycle. No foreign-key cascade
    may discard recipes when the original store archives the identity.
    """
    def __init__(self,store):
        self.store=store
        with store._db() as db,db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS setup_experiments ("
                       "profile_id TEXT NOT NULL, recipe_id TEXT NOT NULL, "
                       "payload TEXT NOT NULL, created_at TEXT NOT NULL, "
                       "PRIMARY KEY(profile_id,recipe_id))")
            # Recover the unpublished D2 draft table if a developer has run it.
            if db.execute("PRAGMA foreign_key_list(setup_experiments)").fetchall():
                db.execute("ALTER TABLE setup_experiments RENAME TO setup_experiments_draft")
                db.execute("CREATE TABLE setup_experiments (profile_id TEXT NOT NULL,"
                           "recipe_id TEXT NOT NULL,payload TEXT NOT NULL,created_at TEXT NOT NULL,"
                           "PRIMARY KEY(profile_id,recipe_id))")
                db.execute("INSERT INTO setup_experiments SELECT * FROM setup_experiments_draft")
                db.execute("DROP TABLE setup_experiments_draft")

    @staticmethod
    def _active(db,owner):
        from profiles import ProfileError
        if db.execute("SELECT value FROM preferences WHERE key='active_profile'").fetchone()!=(owner,):
            raise ProfileError("Профиль эксперимента не активен")

    def save(self,owner,recipe):
        from profiles import ProfileError,_utc
        try:
            _uuid(owner)
            with self.store._db() as db,db:
                db.execute("BEGIN IMMEDIATE")
                self._active(db,owner)
                return insert(db,owner,recipe,_utc())
        except (ValueError,TypeError) as exc:
            raise ProfileError("Эксперимент не сохранён: проверьте условия и записи") from exc

    def list(self,owner):
        from profiles import ProfileError
        try:
            _uuid(owner)
            with self.store._db() as db:
                if db.execute("SELECT 1 FROM profiles WHERE profile_id=?",(owner,)).fetchone() is None:
                    raise ProfileError("Профиль не найден")
                return read(db,owner)
        except (ValueError,TypeError) as exc:
            raise ProfileError("Сохранённые эксперименты не подтверждены") from exc

    def delete(self,owner,key):
        from profiles import ProfileError
        _uuid(owner)
        if not isinstance(key,str) or not re.fullmatch("[0-9a-f]{64}",key):
            raise ProfileError("Некорректный идентификатор эксперимента")
        with self.store._db() as db,db:
            db.execute("BEGIN IMMEDIATE")
            self._active(db,owner)
            return bool(db.execute("DELETE FROM setup_experiments WHERE profile_id=? AND recipe_id=?",
                                   (owner,key)).rowcount)
