"""Deterministic strategy tests; no user telemetry or GitHub credentials."""
import copy
import math
import pathlib
import sys
import unittest

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1] / 'app'))
from strategy import analyse, assess, valid, metrics


def state(lap, *, fuel=None, wear=None, age=None, compound=16, safety=0,
          total=12, current=1000, lastlap=90000):
    return {'data': {'lap': lap, 'total': total, 'fuel': 50.0-lap*1.25 if fuel is None else fuel,
                     'wear': [lap*2.0]*4 if wear is None else list(wear),
                     'age': lap-1 if age is None else age,
                     'compound': compound, 'safety': safety,
                     'current': current, 'lastlap': lastlap}}


def laps(n, *, cautions=(), total=12):
    return [(i*90., state(i, safety=int(i in cautions), total=total)) for i in range(1, n+1)]


class StrategyTests(unittest.TestCase):
    def test_empty(self):
        self.assertIn('Ожидание', analyse([]))
        self.assertIsNone(assess([])['fuel'])

    def test_malformed_data_rejected(self):
        for key, value in [('wear',[3, 5]),('wear',[2,math.nan,3,4]),('fuel',math.inf),('fuel',-1),('lap',0),('age',-1),('compound',999)]:
            with self.subTest(key=key,value=value):
                d=state(1)['data'];d[key]=value
                self.assertFalse(valid(d))
        self.assertEqual(assess([(0,{'data':{'lap':1}})])['status'],'invalid')

    def test_single_lap_never_estimates_rate(self):
        a=assess(laps(3))
        self.assertEqual(a['fuel']['sample_laps'],1)
        self.assertIsNone(a['fuel']['forecast_kg'])
        self.assertIsNone(a['tyres']['to_reference_laps'])

    def test_clean_rates_and_order(self):
        rows=laps(7)
        a=assess(rows)
        self.assertEqual(a['fuel']['sample_laps'],5)
        self.assertEqual(a['tyres']['sample_laps'],5)
        self.assertAlmostEqual(a['fuel']['kg_per_lap'],1.25)
        self.assertEqual(a['tyres']['pp_per_lap'],[2.0]*4)
        self.assertGreater(a['tyres']['to_reference_laps'],1)
        self.assertLess(a['fuel']['forecast_kg'],50)
        self.assertIn('Инженер:',analyse(rows))
        self.assertIn('Алекс:',analyse(rows,'Алекс'))
        self.assertNotIn('Владимир:',analyse(rows,'Алекс'))

    def test_green_fuel_independent_from_same_compound_pit(self):
        x=laps(10)
        # Lap 6: driver pits for another set of the SAME compound, wear drops.
        t,state6=x[5]
        state6['data']['age']=0
        state6['data']['wear']=[1.0]*4
        # All subsequent laps on that replacement set.
        for index in range(6,len(x)):
            a=x[index][1]['data']
            a['age']=index-5
            a['wear']=[1.0+2.0*(index-5)]*4
        a=assess(x)
        self.assertEqual(a['pit_transitions_detected'],1)
        self.assertEqual(a['fuel']['sample_laps'],8)
        self.assertEqual(a['tyres']['sample_laps'],4)
        self.assertAlmostEqual(a['tyres']['pp_per_lap'][0],2.0)

    def test_safety_car_intervals_excluded_for_both_models(self):
        a=assess(laps(10,cautions=(4,5)))
        self.assertGreater(a['excluded_caution_laps'],0)
        self.assertLess(a['fuel']['sample_laps'],8)
        self.assertLess(a['tyres']['sample_laps'],8)
        self.assertIn('Исключено',analyse(laps(10,cautions=(4,5))))

    def test_partial_lap_fraction_when_timing_available(self):
        rows=laps(7)
        a=assess(rows)
        self.assertAlmostEqual(a['fuel']['remaining_laps'],6-1/90,places=3)
        self.assertTrue(a['fuel']['uses_partial_lap'])
        r2=copy.deepcopy(rows);r2[-1][1]['data']['lastlap']=0
        b=assess(r2)
        self.assertAlmostEqual(b['fuel']['remaining_laps'],6.0)
        self.assertFalse(b['fuel']['uses_partial_lap'])

    def test_flashback_discards_all_pre_reset_laps(self):
        raw=laps(8)
        raw += [(80.+(i-1)*90.,state(i)) for i in range(2,7)]
        result=assess(raw)
        self.assertEqual(result['status'],'ok')
        self.assertLess(result['fuel']['sample_laps'],7)

    def test_does_not_invent_invalid_full_laps(self):
        r=laps(9)
        r[5]=(r[5][0],{'data':{'lap':6}})
        a=assess(r)
        self.assertLess(a['fuel']['sample_laps'],7)
        self.assertEqual(a['tyres']['sample_laps'],a['fuel']['sample_laps'])

    def test_finish_marker_resets_time_on_total_lap(self):
        r=laps(8,total=8)
        r[-1]=(630.,state(8,age=7,total=8,current=88000,lastlap=90000))
        r.append((631.,state(8,age=8,total=8,current=16,lastlap=89500)))
        a=assess(r)
        self.assertTrue(a['finished_observed'])
        self.assertEqual(a['fuel']['remaining_laps'],0)
        self.assertAlmostEqual(a['fuel']['forecast_kg'],r[-1][1]['data']['fuel'])
        self.assertIn('финишный остаток',analyse(r))
        self.assertNotIn('прогноз на финише',analyse(r))

    def test_wear_alert_not_pit_instruction(self):
        r=laps(8,total=30)
        for _,s in r:
            s['data']['wear']=[42 + s['data']['lap']*3]*4
        a=assess(r)
        self.assertIn('Износ',a['recommendation'])
        self.assertNotIn('пит-стоп сейчас',analyse(r))
        self.assertIn('не пит-окно',analyse(r))

    def test_caution_recommendation(self):
        r=laps(9)
        r[-1][1]['data']['safety']=1
        self.assertIn('нейтрализация',assess(r)['recommendation'])

    def test_current_stint_does_not_mix_prior_compound(self):
        r=laps(10)
        for i in range(6,10):
            r[i][1]['data']['compound']=18
            r[i][1]['data']['age']=i-6
            r[i][1]['data']['wear']=[2*(i-6)]*4
        a=assess(r)
        self.assertEqual(a['pit_transitions_detected'],1)
        self.assertEqual(a['tyres']['sample_laps'],3)
        self.assertIsNotNone(a['tyres']['to_reference_laps'])
        self.assertEqual(a['fuel']['sample_laps'],8)

if __name__ == '__main__':
    unittest.main()
