"""Verified F1 25 2026 Season Pack Session packet metadata.

Input: header format 2026, packet ID 1, version 1, total length 926.
Packed 29-byte header, with session type at byte 35 and track id at 36.
No filename guessing and no interpolation of unknown circuit names.
Source layout: F1 25 2026 Season Pack UDP spec, Session packet.
"""
import struct

SESSION_TYPES = {
    1:'Практика 1',2:'Практика 2',3:'Практика 3',4:'Короткая практика',
    5:'Квалификация 1',6:'Квалификация 2',7:'Квалификация 3',
    8:'Короткая квалификация',9:'Один быстрый круг',
    10:'Спринт-квалификация 1',11:'Спринт-квалификация 2',
    12:'Спринт-квалификация 3',13:'Короткая спринт-квалификация',
    14:'Один круг спринт-квалификации',
    15:'Гонка',16:'Гонка 2',17:'Гонка 3',18:'Заезд на время'
}
TRACKS = {
    0:'Мельбурн',2:'Шанхай',3:'Бахрейн',4:'Барселона',5:'Монако',
    6:'Монреаль',7:'Сильверстоун',9:'Хунгароринг',10:'Спа',
    11:'Монца',12:'Сингапур',13:'Сузука',14:'Абу-Даби',
    15:'Остин',16:'Интерлагос',17:'Шпильберг',19:'Мехико',
    20:'Баку',26:'Зандворт',27:'Имола',29:'Джидда',30:'Майами',
    31:'Лас-Вегас',32:'Лосаил',39:'Сильверстоун (реверс)',
    40:'Шпильберг (реверс)',41:'Зандворт (реверс)',42:'Мадрид'
}


def from_packet(packet):
    if (not isinstance(packet, bytes) or len(packet) != 926
        or packet[:2] != bytes.fromhex('ea07')
        or packet[5] != 1 or packet[6] != 1):
        return None
    session_type = packet[35]
    circuit_id = struct.unpack_from('<b', packet, 36)[0]
    return {'session_type': SESSION_TYPES.get(session_type, 'Неизвестно'),
            'circuit': TRACKS.get(circuit_id, 'Неизвестно'),
            'session_type_id': session_type if session_type in SESSION_TYPES else None,
            'circuit_id': circuit_id if circuit_id in TRACKS else None}
