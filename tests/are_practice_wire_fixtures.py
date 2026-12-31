"""Independent synthetic UDP stimuli for all 20 one-control experiments.

The driver inputs and measured post-edit response are explicitly synthetic:
no archive fitting, no assertion about real F1 physics or improvement from
a particular direction. Each selected edit is written to the synthetic wire
fixture only; real receiver, diagnosis and evaluation consume the packets.
"""
import struct
from functools import lru_cache
from itertools import groupby
from setup_telemetry import FIELDS
from test_setup_engineering_block_b_095 import collect

CASES={p:p for p in ("front_wing","rear_wing","off_throttle_diff","front_suspension","rear_suspension","front_anti_roll_bar","rear_anti_roll_bar","front_ride_height","rear_ride_height")}
CASES.update(front_camber=None,rear_camber=None,rear_toe="rear_anti_roll_bar",front_toe="front_toe",on_throttle_diff="on_throttle_diff",brake_pressure="brake_pressure",front_brake_bias="front_brake_bias")
@lru_cache(maxsize=40)
def source(case,laps):
    captured=[]
    collect(direct=case,laps=laps,packet_sink=lambda raw,t:captured.append((raw,t)))
    return tuple(captured)
def measured_frames(case,laps,parameter):
    for t,rows in groupby(source(case,laps),key=lambda item:item[1]):
        frame=tuple(raw for raw,_ in rows)
        yield from ((raw,t) for raw in frame)
        n=round(t*2);dist=950 if n==0 else ((n-1)%20)*50
        expected=250 if parameter=="on_throttle_diff" else 100 if parameter in ("brake_pressure","front_brake_bias") else None
        if dist!=expected:continue
        for j in (1,2):
            for raw in frame:
                b=bytearray(raw);k=b[6];o=29
                if k==2:struct.pack_into("<f",b,49,dist+j*10.)
                if k==0:struct.pack_into("<f",b,o,dist+j*10.)
                if k==6:
                    old=struct.unpack_from("<H",b,o)[0]
                    struct.pack_into("<H",b,o,old+(j*2 if expected==250 else -j*2))
                if k==13:
                    # Independent synthetic wheel velocities at this extra
                    # measured point. Equal front/rear spin for braking.
                    speed=150+(j*2 if expected==250 else -j*2)
                    struct.pack_into("<4f",b,o+48,*([speed/3.6]*4))
                yield bytes(b),t+j*.1
def control_packets(parameter, *,offset=0.,lap_offset=0,garage=False,garage_lap=5,laps=3,value=None,variant=False):
    case=CASES.get(parameter)
    wear=parameter in FIELDS[16:] or parameter.endswith("_camber")
    wheel=(FIELDS.index(parameter)-16 if parameter in FIELDS[16:] else 2 if parameter=="front_camber" else 0) if wear else None
    for raw,t in measured_frames(case,laps,parameter):
        if garage and t>1:break
        b=bytearray(raw);n=round(t*2);o=29;k=b[6];dist=950 if n==0 else ((n-1)%20)*50
        struct.pack_into("<fII",b,15,t+offset,round((t+offset)*100)+1,round((t+offset)*100)+1)
        if k==1:b[2]=25
        if k==5 and value is not None:
            i=FIELDS.index(parameter)
            if i<4:b[o+i]=int(value)
            elif i<8:struct.pack_into("<f",b,o+4+4*(i-4),value)
            elif i<16:b[o+20+i-8]=int(value)
            else:struct.pack_into("<f",b,o+29+4*(i-16),value)
        if k==7 and variant:struct.pack_into("<f",b,34,25.-n*.05)
        if k==7 and parameter=="front_brake_bias" and value is not None:b[o+3]=int(value)
        if k==10 and (variant or wear):
            w=max(0,n-(20 if variant else 0));rates=[.06 if wear else .02]*4
            if wear:rates[wheel]=.065 if variant else .12
            struct.pack_into("<4f",b,29,*[2.+w*r for r in rates])
        if k==2:
            b[62]+=lap_offset
            if garage:b[62]=garage_lap;b[o+44]=0;struct.pack_into("<f",b,49,0.)
        if k==6 and parameter=="front_toe" and dist in (150,200):
            struct.pack_into("<Hfff",b,o,140,.05,.16 if dist==150 else .30,.35)
        if k==6 and garage:struct.pack_into("<H",b,o,0)
        if k==13 and variant and parameter=="front_suspension" and dist==200:
            # Explicitly improved synthetic front-axle response.
            struct.pack_into("<4f",b,o,10.,10.,10.,10.)
            struct.pack_into("<4f",b,o+32,1.,1.,1.,1.)
            struct.pack_into("<4f",b,o+172,100.,100.,100.,100.)
        if k==13 and variant and parameter=="rear_suspension" and dist==200:
            # Explicitly worsened synthetic rear-axle response.
            struct.pack_into("<4f",b,o,18.,18.,10.,10.)
            struct.pack_into("<4f",b,o+32,5.,5.,1.,1.)
            struct.pack_into("<4f",b,o+172,30.,30.,100.,100.)
        yield bytes(b),t+offset
