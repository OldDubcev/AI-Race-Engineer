"""QoL regression tests: never require a GUI, PS5 or private user data."""
import json
import contextlib
import pathlib
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'app'))

import bookmarks
from qol import PacketHealth, completed_lap_index, last_completed_lap


class QoLTests(unittest.TestCase):
    def test_session_metadata_packet_2026_and_legacy_recording(self):
        from session_metadata import from_packet
        from replay import recording_info
        import zlib
        packet=bytearray(926)
        packet[:2] = bytes.fromhex('ea07')
        packet[5]=1
        packet[6]=1
        packet[35]=15  # Race
        packet[36]=3   # Bahrain
        self.assertEqual(from_packet(bytes(packet))['session_type'],'Гонка')
        self.assertEqual(from_packet(bytes(packet))['circuit'],'Бахрейн')
        self.assertIsNone(from_packet(bytes(packet[:-1])))
        with tempfile.TemporaryDirectory() as root:
            p=pathlib.Path(root)/'session.sqlite'
            with contextlib.closing(sqlite3.connect(p)) as db, db:
                db.execute('create table snapshots(t real,state text)')
                db.execute('create table packets(t real,b blob)')
                db.execute('insert into snapshots values (?,?)',
                           (1,json.dumps({'data':{'lap':1}})))
                db.execute('insert into packets values (?,?)',
                           (0,zlib.compress(bytes(packet))))
            details=recording_info(p)
            self.assertEqual(details['session'],'Гонка')
            self.assertEqual(details['circuit'],'Бахрейн')

    def test_unknown_circuit_and_type_not_fabricated(self):
        from session_metadata import from_packet
        packet=bytearray(926)
        packet[:2]=bytes.fromhex('ea07')
        packet[5]=1
        packet[6]=1
        packet[35]=250
        packet[36]=254
        self.assertEqual(from_packet(bytes(packet))['circuit'],'Неизвестно')
        self.assertEqual(from_packet(bytes(packet))['session_type'],'Неизвестно')

    def test_udp_recovering_health_and_replay_override(self):
        health = PacketHealth(window=3, stale=2)
        self.assertEqual(health.status(0)['state'], 'ОЖИДАНИЕ UDP')
        health.record(5)
        health.record(5.1)
        self.assertEqual(health.status(5.2)['state'], 'LIVE')
        self.assertGreater(health.status(5.2)['rate'], 0)
        self.assertEqual(health.status(8)['state'], 'СИГНАЛ ПОТЕРЯН')
        self.assertEqual(health.status(8, replay=True)['state'], 'REPLAY')
        health.record(9)
        self.assertEqual(health.status(9.1)['state'], 'LIVE')

    def test_udp_clock_discontinuity_is_not_connected(self):
        health = PacketHealth()
        health.record(20)
        self.assertEqual(health.status(15)['state'], 'ОЖИДАНИЕ UDP')

    def test_lap_completed_only_after_transition_and_replay_seek(self):
        rows = [(1, {'data': {'lap': 1, 'lastlap': 0}}),
                (2, {'data': {'lap': 1, 'lastlap': 0}}),
                (3, {'data': {'lap': 2, 'lastlap': 92501, 'compound': 17}}),
                (4, {'data': {'lap': 2, 'lastlap': 92501}}),
                (5, {'data': {'lap': 3, 'lastlap': 92331, 'compound': 16}})]
        indexed = completed_lap_index(rows)
        self.assertEqual(len(indexed), len(rows))
        self.assertIsNone(indexed[1])
        self.assertEqual(indexed[2]['time_ms'], 92501)
        self.assertEqual(indexed[3]['lap'], 1)
        self.assertEqual(indexed[4]['lap'], 2)
        self.assertEqual(last_completed_lap(rows, 2), indexed[2])
        self.assertEqual(last_completed_lap(rows, 4), indexed[4])

    def test_lap_skipped_transition_missing_lap_unknown(self):
        rows = [(1, {'data': {'lap': 1, 'lastlap': 0}}),
                (2, {'data': {'lap': 4, 'lastlap': 90000}})]
        self.assertIsNone(completed_lap_index(rows)[-1])

    def test_bookmarks_atomic_and_do_not_modify_original_sqlite(self):
        with tempfile.TemporaryDirectory() as tmp:
            race = pathlib.Path(tmp) / 'race.sqlite'
            with contextlib.closing(sqlite3.connect(race)) as conn, conn:
                conn.execute('create table snapshots(t real,state text)')
            original = race.read_bytes()
            a = bookmarks.add(race, 48.2, 'Пит-стоп')
            b = bookmarks.add(race, 120.4, 'Ошибка')
            self.assertEqual(len(bookmarks.read(race)), 2)
            bookmarks.rename(race, a['id'], 'Обгон')
            self.assertEqual(bookmarks.read(race)[0]['label'], 'Обгон')
            bookmarks.delete(race, b['id'])
            self.assertEqual(len(bookmarks.read(race)), 1)
            self.assertEqual(race.read_bytes(), original)
            self.assertTrue(bookmarks.sidecar(race).is_file())

    def test_malformed_bookmarks_cannot_damage_recording(self):
        with tempfile.TemporaryDirectory() as tmp:
            race = pathlib.Path(tmp) / 'session.sqlite'
            race.write_bytes(b'original')
            bookmarks.sidecar(race).write_text('{"markers": []}', encoding='utf-8')
            with self.assertRaises(bookmarks.BookmarkError):
                bookmarks.read(race)
            self.assertEqual(race.read_bytes(), b'original')
            with self.assertRaises(bookmarks.BookmarkError):
                bookmarks.add(race, 1, 'abc')


if __name__ == '__main__':
    unittest.main()
