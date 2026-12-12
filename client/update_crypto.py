"""Read-only validation of signed release bundles, legacy v1 and modular v2.

v1 remains byte-for-byte compatible with Version Manager 1.5.1. v2 is
available only after the user installs v0.5.2 using the legacy format.
No code is executed during verification.
"""
import base64
import hashlib
import io
import json
import pathlib
import re
import stat
import zipfile

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

ASSET = 'AI-Race-Engineer.bundle.zip'
MANIFEST = 'are-release.json'
APP_FILES = frozenset({'version.json','race.py','storage.py','replay.py','strategy.py','README.txt','QA_REPORT.txt'})
BUNDLE_FILES = frozenset({'app.areupdate','manager.py','update_center.py','update_crypto.py','update_worker.py','release_history.json'})
MAX_BUNDLE = 20 * 1024 * 1024
MAX_UNPACKED = 28 * 1024 * 1024
MAX_MEMBERS = 128
MANAGER_VERSION = '1.6'
SIGNED_V1 = frozenset({'product','tag','filename','sha256','size','key_id','data_schema','min_manager'})
SIGNED_V2 = SIGNED_V1 | {'bundle_protocol','app_members','manager_members'}
_VERSION = re.compile(r'(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\Z')
_ROOT_PY = re.compile(r'(?:[a-z][a-z0-9_]*|__init__)\.py\Z')
_NESTED_PY = re.compile(r'ui/(?:[a-z][a-z0-9_]*/)*(?:[a-z][a-z0-9_]*|__init__)\.py\Z')
_ASSET = re.compile(r'assets/(?:[a-z0-9_]+/)*[a-z0-9_]+\.(?:png|webp|json)\Z')

class UpdateError(RuntimeError):
    pass

def canonical(d):
    return json.dumps(d,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode('utf-8')

def sha256(path):
    h=hashlib.sha256()
    with pathlib.Path(path).open('rb') as f:
        for part in iter(lambda:f.read(1024*1024),b''):
            h.update(part)
    return h.hexdigest()

def version_tuple(v):
    if not isinstance(v,str) or not _VERSION.fullmatch(v):
        raise ValueError('invalid version')
    return tuple(int(k) for k in v.split('.'))

def safe_app_member(name):
    """Only known root files, Python modules and scoped UI/resource paths."""
    if not isinstance(name,str) or not (1 <= len(name) <= 120):
        return False
    if not name.isascii() or name != name.strip():
        return False
    if any(x in name for x in ('\\','..',':','//','\x00')):
        return False
    if name in APP_FILES:
        return True
    if name.lower()!=name:
        return False
    return bool(_ROOT_PY.fullmatch(name) or _NESTED_PY.fullmatch(name) or _ASSET.fullmatch(name))

def _members(values,validator):
    if not isinstance(values,list) or not 1<=len(values)<=MAX_MEMBERS:
        raise ValueError('invalid member list')
    if values!=sorted(set(values)) or len({n.casefold() for n in values})!=len(values):
        raise ValueError('duplicate/noncanonical names')
    if not all(validator(v) for v in values):
        raise ValueError('unsafe file names')
    return frozenset(values)

def validate_manifest(raw, trusted_keys, expected_tag):
    try:
        if len(raw)>128*1024: raise ValueError('manifest too large')
        d=json.loads(raw); signed=d['signed']
        if not isinstance(d,dict) or set(d)!={'signed','signature'} or not isinstance(signed,dict):
            raise ValueError('manifest schema')
        protocol=signed.get('bundle_protocol',1)
        if type(protocol) is not int or protocol not in (1,2): raise ValueError('unsupported protocol')
        if set(signed)!=(SIGNED_V1 if protocol==1 else SIGNED_V2): raise ValueError('schema')
        if signed['product']!='AI Race Engineer' or signed['tag']!=expected_tag or signed['filename']!=ASSET:
            raise ValueError('release identity')
        if not isinstance(signed['tag'],str) or not signed['tag'].startswith('v'):
            raise ValueError('tag')
        version_tuple(signed['tag'][1:])
        if type(signed['size']) is not int or not 1<=signed['size']<=MAX_BUNDLE:
            raise ValueError('size')
        if type(signed['data_schema']) is not int or signed['data_schema']!=1:
            raise ValueError('unsupported data schema')
        if protocol==1:
            if signed['min_manager']!='1.5':raise ValueError('legacy manager requirement')
        else:
            if version_tuple(signed['min_manager']+'.0') > version_tuple(MANAGER_VERSION+'.0'):
                raise ValueError('manager upgrade required')
            app_names=_members(signed['app_members'],safe_app_member)
            manager_names=_members(signed['manager_members'],lambda name: name in BUNDLE_FILES)
            if not APP_FILES<=app_names or manager_names!=BUNDLE_FILES:
                raise ValueError('required files missing')
        if not isinstance(signed['sha256'],str) or not re.fullmatch('[0-9a-f]{64}',signed['sha256']):
            raise ValueError('sha256')
        key=trusted_keys[signed['key_id']]
        if not isinstance(key,bytes) or len(key)!=32:raise ValueError('key')
        sig=base64.b64decode(d['signature'],validate=True)
        if len(sig)!=64:raise ValueError('signature length')
        Ed25519PublicKey.from_public_bytes(key).verify(sig,canonical(signed))
        return signed
    except (ValueError,TypeError,KeyError,UnicodeError,InvalidSignature) as exc:
        raise UpdateError('Подлинность или совместимость обновления не подтверждена') from exc

def _read_zip(data, expected, limit, allow_nested=False):
    try:
        with zipfile.ZipFile(io.BytesIO(data),'r') as z:
            items=z.infolist()
            names=[x.filename for x in items]
            if len(items)>MAX_MEMBERS or set(names)!=expected or len(items)!=len(expected):
                raise ValueError('unexpected, missing or duplicate files')
            if sum(x.file_size for x in items)>limit:raise ValueError('zip bomb')
            for i in items:
                if (i.is_dir() or i.flag_bits & 1 or i.file_size>limit or
                    (not allow_nested and ('/' in i.filename or '\\' in i.filename)) or
                    (i.create_system==3 and stat.S_ISLNK(i.external_attr>>16))):
                    raise ValueError('unsafe ZIP entry')
            return {name:z.read(name) for name in names}
    except (zipfile.BadZipFile,RuntimeError,ValueError,KeyError) as exc:
        raise UpdateError('Внутренняя структура архива недопустима') from exc

def validate_bundle(path,manifest_raw,trusted_keys,tag):
    p=pathlib.Path(path)
    signed=validate_manifest(manifest_raw,trusted_keys,tag)
    if not p.is_file() or p.is_symlink() or p.stat().st_size!=signed['size'] or sha256(p)!=signed['sha256']:
        raise UpdateError('Повреждён загруженный пакет обновления')
    protocol=signed.get('bundle_protocol',1)
    managers=frozenset(signed['manager_members']) if protocol==2 else BUNDLE_FILES
    app_members=frozenset(signed['app_members']) if protocol==2 else APP_FILES
    files=_read_zip(p.read_bytes(),managers,MAX_UNPACKED)
    app=_read_zip(files['app.areupdate'],app_members,MAX_UNPACKED,allow_nested=protocol==2)
    try:
        meta=json.loads(app['version.json'])
        if (meta['product']!='AI Race Engineer' or meta['version']!=tag[1:] or
            meta.get('data_schema',1)!=signed['data_schema']):
            raise ValueError('app metadata')
        if (type(meta.get('bundle_protocol',1)) is not int or
            meta.get('bundle_protocol',1)!=protocol):
            raise ValueError('app protocol')
        if set(meta['sha256'])!=app_members-{'version.json'}:
            raise ValueError('app file list')
        for name,h in meta['sha256'].items():
            if not safe_app_member(name) or not re.fullmatch('[0-9a-f]{64}',h) or hashlib.sha256(app[name]).hexdigest()!=h:
                raise ValueError('app hash mismatch '+name)
        for name,data in {**files,**app}.items():
            if name.endswith('.py'): compile(data,name,'exec')
        notes=json.loads(files['release_history.json'])
        if not isinstance(notes,dict):raise ValueError('release notes')
    except (ValueError,KeyError,TypeError,UnicodeDecodeError,SyntaxError) as exc:
        raise UpdateError('Внутренняя проверка обновления не пройдена') from exc
    return {'signed':signed,'manager_files':{k:v for k,v in files.items() if k!='app.areupdate'},'app_files':app,'notes':notes}

def load_trusted_keys(path):
    try:
        obj=json.loads(pathlib.Path(path).read_text(encoding='utf-8'))
        if set(obj)!={'primary'}:raise ValueError('unexpected trusted keys')
        keys={name:base64.b64decode(value,validate=True) for name,value in obj.items()}
        if any(len(v)!=32 for v in keys.values()):raise ValueError('public key length')
        return keys
    except (OSError,ValueError,TypeError,KeyError) as exc:
        raise UpdateError('Нет корректного доверенного ключа выпуска. Выполните настройку GitHub.') from exc
