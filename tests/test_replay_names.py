"""Regression: a shorter F1 participant packet must not erase known driver names.

Uses synthetic packets only. User recordings are never bundled or uploaded.
"""
import ast
import contextlib
import json
import pathlib
import sqlite3
import struct
import sys
import tempfile
import unittest

ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'app'))
from replay import load, merge_participant_names, restore_participant_names


def state(names, lap, idx=21):
    return {'data':{'lap':lap},'field':{'names':names},'idx':idx}


def packet(clock):
    b=bytearray(29)
    b[:2]=b'\xea\x07'
    b[5]=1;b[6]=6
    struct.pack_into('<fII', b, 15, clock, 0, 0)
    return bytes(b)


class ParticipantNameTests(unittest.TestCase):
    def test_shorter_list_does_not_erase_player(self):
        previous={i:f'DRIVER {i}' for i in range(22)}
        current={i:f'DRIVER {i}' for i in range(20)}
        result=merge_participant_names(previous, current)
        self.assertEqual(len(result),22)
        self.assertEqual(result[21],'DRIVER 21')
        self.assertEqual(result[20],'DRIVER 20')

    def test_replay_names_restored_after_mid_race_retirements(self):
        raw=[
            (1.0,state({'0':'NORRIS','21':'VERSTAPPEN'},17)),
            (2.0,state({'0':'NORRIS'},27)),
            (3.0,state({'0':'NORRIS'},28)),
        ]
        out=restore_participant_names(raw)
        self.assertEqual([x[1]['field']['names'][21] for x in out],['VERSTAPPEN']*3)
        self.assertEqual(out[-1][1]['field']['names'][0],'NORRIS')

    def test_overrides_only_with_explicit_valid_name(self):
        res=merge_participant_names({'21':'FIRST','0':'ONE'}, {'21':'','0':'NEW'})
        self.assertEqual(res[21],'FIRST')
        self.assertEqual(res[0],'NEW')
        self.assertNotIn(-1, merge_participant_names({}, {'-1':'WRONG'}))
        self.assertNotIn(24, merge_participant_names({}, {'24':'WRONG'}))

    def test_sessions_do_not_share_cache(self):
        first=restore_participant_names([(1,state({'21':'FIRST'},1))])
        second=restore_participant_names([(1,state({'21':'SECOND'},1))])
        self.assertEqual(first[0][1]['field']['names'][21],'FIRST')
        self.assertEqual(second[0][1]['field']['names'][21],'SECOND')

    def test_rewind_names_do_not_leak_from_discarded_frames(self):
        # The input is the cleaned timeline after Replay has dropped Flashbacks.
        rows=restore_participant_names([(10,state({'0':'ONE'},2)),(20,state({},3))])
        self.assertEqual(rows[-1][1]['field']['names'],{0:'ONE'})
        self.assertNotIn(21,rows[-1][1]['field']['names'])

    def test_load_clean_replay_merges_partial_lists(self):
        with tempfile.TemporaryDirectory() as d:
            path=pathlib.Path(d)/'test.sqlite'
            with contextlib.closing(sqlite3.connect(path)) as db, db:
                db.execute('create table snapshots (t real,state text)')
                db.execute('create table packets (t real,b blob)')
                for i,names in enumerate(({'0':'NORRIS','21':'VERSTAPPEN'}, {'0':'NORRIS'}, {'0':'NORRIS'}),start=1):
                    db.execute('insert into snapshots values (?,?)',(float(i),json.dumps(state(names,i))))
                for i,t in enumerate((0.5,1.5,2.5,3.5)):
                    db.execute('insert into packets values (?,?)',(t,packet(float(i*10+1))))
            out=load(path,True)
            self.assertEqual(len(out),3)
            for i,(clock,s) in enumerate(out):
                self.assertEqual(s['field']['names'][21],'VERSTAPPEN')
                self.assertEqual(s['data']['lap'],i+1)

    def test_live_refresh_merges_instead_of_overwriting(self):
        source=(ROOT/'app'/'race.py').read_text(encoding='utf-8')
        self.assertIn("fd['names']=merge_participant_names(field.get('names'),fd['names'])",source)
        # Parsing also verifies this won't break Python syntax on Windows.
        ast.parse(source)


if __name__=='__main__':unittest.main()
