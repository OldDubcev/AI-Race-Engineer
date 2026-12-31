"""Traffic hints from simultaneous LapData, not leaderboard intervals.

Distances are along the circuit, not Euclidean separation or dirty-air
measurements. A nearby car is only a possible confounder. Missing roster or
inconsistent active slots never prove clear track.
"""
import math
import struct

CLEAR, NEAR, UNKNOWN = "clear", "near", "unknown"
TRAFFIC_EXCLUSIONS = frozenset(("traffic_near", "traffic_unknown"))
ROSTER_TTL = 60.
# Provisional conservative radius, including one lap down/up and line wrap.
NEAR_METRES = 250.
PRIORITY = {CLEAR:0, UNKNOWN:1, NEAR:2}


def merge(a,b):
    return max((a,b),key=PRIORITY.__getitem__)


def decode_lap_slots(packet):
    if (not isinstance(packet,bytes) or len(packet)!=1399 or
            packet[:2]!=b"\xea\x07" or packet[5:7]!=bytes((1,2)) or
            packet[27]>=24 or not any(packet[7:15])):
        return None
    return tuple((struct.unpack_from("<f",packet,o+20)[0],
                  packet[o+32],packet[o+34],packet[o+44],packet[o+45])
                 for o in range(29,29+24*57,57))


def decode_roster_count(packet):
    if (isinstance(packet,bytes) and len(packet)==1470 and
            packet[:2]==b"\xea\x07" and packet[5:7]==bytes((1,4)) and
            packet[27]<24 and any(packet[7:15]) and 1<=packet[29]<=24):
        return packet[29]
    return None


def classify(slots, player, length, roster_count):
    """Returns near even with incomplete roster, clear only with complete data.

    Ignore explicit garage cars, not outlaps or lapped traffic. Result statuses
    with no usable driving state remain unknown. Pit lane proximity is treated
    conservatively; along-track proximity cannot distinguish parallel lanes.
    """
    if (not isinstance(slots,tuple) or len(slots)!=24 or
            type(player) is not int or not 0<=player<24 or
            type(length) is not int or not 1000<=length<=30000):
        return UNKNOWN
    def valid_distance(x, driver):
        # F1 reports a signed distance from the timing line. Outlaps (and
        # interrupted inlaps) can run almost one full lap below zero.
        # Modulo is valid only inside the bounded physical lap range.
        minimum = -length if driver in (2, 3) else -100
        return type(x) in (int,float) and math.isfinite(x) and minimum<=x<=length+100
    own,pos,pit,driver,result=slots[player]
    if not valid_distance(own,driver) or driver not in (1,2,3,4) or result!=2 or pit!=0:
        return UNKNOWN
    # Occupied slots require a real result state; classification position
    # is not required in practice. Inactive unranked slots are ambiguous.
    # No assumption that m_numActiveCars is a slot prefix.
    occupied=0
    uncertain=False
    for i,(dist,p,pit,d,r) in enumerate(slots):
        if r in (0,1) and p==0 and d==0 and pit==0:
            continue
        if not 0<=p<=24 or r not in range(1,8) or pit not in (0,1,2) or d not in range(5):
            uncertain=True
            continue
        occupied+=1
        if i==player:
            continue
        if d==0 and r in (1,2):
            continue
        if d==0 or not valid_distance(dist,d):
            uncertain=True
            continue
        delta=(dist-own)%length
        if min(delta,length-delta)<=NEAR_METRES:
            return NEAR
    if (uncertain or type(roster_count) is not int or
            occupied!=roster_count):
        return UNKNOWN
    return CLEAR


def event_state(bins, index, *, radius=1):
    """Require surrounding distance bins for local evidence."""
    states=bins if isinstance(bins,dict) else dict(bins)
    relevant=[states.get(i,UNKNOWN) for i in range(index-radius,index+radius+1)]
    return max(relevant,key=PRIORITY.__getitem__)


def local_proximity(slots,player,length,roster_count,now,previous,*,strict):
    """Directional local *observation* context, not a strict A/B waiver.

    A following car 100–250 m back which is not closing quickly cannot by
    proximity alone establish interference. Unknown chronology, passing/side
    by side, ahead, or closing rapidly stay uncertain/near. Whole-lap strict
    classification remains unchanged.
    """
    if strict!=NEAR or previous is None:
        return strict
    old_time,old=previous
    if (not isinstance(old,tuple) or len(old)!=24 or not 0<now-old_time<=.5
            or not isinstance(slots,tuple) or len(slots)!=24
            or type(roster_count) is not int):
        return NEAR
    # A valid signed outlap/inlap distance is still physically located on
    # the circuit. Cars far from this measurement cannot veto a local
    # following-car assessment merely because they are on a different run.
    # Near pit/outlap/inlap cars, invalid positions and unknown chronology
    # remain conservative. This does NOT change strict comparison traffic.
    def position(slot):
        d,pos,pit,driver,result=slot
        minimum=-length if driver in (2,3) else -100
        return (type(d) in (int,float) and math.isfinite(d) and minimum<=d<=length+100
                and 0<=pos<=24 and pit in (0,1,2) and driver in (1,2,3,4) and result==2)
    own=slots[player]
    if (not position(own) or not position(old[player]) or own[2:]!=old[player][2:]
            or own[2]!=0 or own[3] not in (1,4)):
        return NEAR
    occupied=0
    following=0
    for i,slot in enumerate(slots):
        d,pos,pit,driver,result=slot
        if result in (0,1) and pos==0 and driver==0 and pit==0:
            continue
        occupied+=1
        if i==player or driver==0 and result in (1,2):
            continue
        if not position(slot):
            return NEAR
        delta=(d-own[0]+length/2)%length-length/2
        if abs(delta)>NEAR_METRES:
            # At this snapshot the car is independently known to be far
            # away; a previous nearby observation does not qualify as a
            # steady following car. If its history is unknown, stay cautious.
            if not position(old[i]):
                return NEAR
            before=(old[i][0]-old[player][0]+length/2)%length-length/2
            if abs(before)<=NEAR_METRES:
                return NEAR
            continue
        if pit!=0 or driver not in (1,4) or delta>=-100 or old[i][2:]!=slot[2:]:
            return NEAR
        if not position(old[i]):
            return NEAR
        before=(old[i][0]-old[player][0]+length/2)%length-length/2
        if before>=-100 or before < -NEAR_METRES or (delta-before)/(now-old_time)>5:
            return NEAR
        following+=1
    return CLEAR if following and occupied==roster_count else NEAR
