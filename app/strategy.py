import statistics, math

def valid(a):
 try:
  return (isinstance(a['lap'],int) and a['lap']>0 and isinstance(a['age'],int) and a['age']>=0 and a['compound'] in (7,8,16,17,18) and len(a['wear'])==4 and all(math.isfinite(x) and 0<=x<=100 for x in a['wear']) and math.isfinite(a['fuel']) and a['fuel']>=0)
 except (KeyError,TypeError,ValueError): return False

def metrics(rows):
 boundaries=[]; last=None; stint=0; caution=False; gap=False; samples=[]; fuels=[]
 for _,s in rows:
  a=s['data']; caution |= a.get('safety',0)!=0
  if not valid(a): gap=True; continue
  if last:
   changed=a['compound']!=last['compound'] or a['age']<last['age'] or max(x-y for x,y in zip(last['wear'],a['wear']))>2
   if changed: stint+=1
   if a['lap']!=last['lap']:
    if a['lap']==last['lap']+1:
     boundaries.append((a,stint,caution or gap)); caution=a.get('safety',0)!=0; gap=False
    else: boundaries.clear(); samples.clear(); fuels.clear(); gap=True
  last=a
 for (a,sa,_),(b,sb,slow) in zip(boundaries,boundaries[1:]):
  if b['lap']!=a['lap']+1 or slow:continue
  f=a['fuel']-b['fuel']; w=[y-x for x,y in zip(a['wear'],b['wear'])]
  if 0<f<10: fuels.append(f)
  if min(w)>=0 and sa==sb==stint and b['age']==a['age']+1:samples.append(w)
 return samples,fuels

def analyse(rows):
 if not rows:return 'Ожидание телеметрии.'
 d=rows[-1][1]['data']; samples,fuels=metrics(rows)
 text=f'Полных кругов текущего комплекта: {len(samples)}'
 if fuels:
  f=statistics.median(fuels[-5:]);text+=f'\nРасход топлива: {f:.2f} кг/кр. ({min(5,len(fuels))} кругов)'
  if valid(d) and isinstance(d.get('total'),int) and d['total']>=d['lap']:
   remaining=d['total']-d['lap']+1;text+=f'\nКонсервативный запас на финише: {d["fuel"]-f*remaining:+.2f} кг'
 else:text+='\nНедостаточно данных расхода.'
 if samples:
  w=[statistics.median(s[i] for s in samples[-5:]) for i in range(4)];text+='\nИзнос ЗЛ / ЗП / ПЛ / ПП: '+' / '.join(f'{v:.2f}' for v in w)+' п.п./кр.'
  if valid(d):
   limits=[max(0,(60-x)/y) for x,y in zip(d['wear'],w) if y>0]
   if limits:text+=f'\nДо условных 60%: {min(limits):.1f} кр.'
 else:text+='\nОжидание полного круга на текущем комплекте.'
 if len(samples)<3 or len(fuels)<3:text+='\nМало данных: прогноз предварительный.'
 return text+'\nОценка, не команда на пит-стоп.'
