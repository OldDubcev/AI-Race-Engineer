"""Verify and stage a signed private GitHub Release. Never install or execute code."""
import base64, hashlib, json, os, pathlib, shutil, stat, subprocess, tempfile, zipfile
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from .private_releases import validate_repo, parse_version

MANIFEST='are-release.json'
PACKAGE='AI-Race-Engineer.areupdate'
EXPECTED={'version.json','race.py','storage.py','replay.py','strategy.py','README.txt','QA_REPORT.txt'}
class UpdateSecurityError(RuntimeError): pass
def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def verify_manifest(raw, trusted_keys, tag):
    if len(raw)>131072: raise UpdateSecurityError('Слишком большой манифест')
    try:
        doc=json.loads(raw); signed=doc['signed']
        required={'product','tag','filename','sha256','size','key_id','data_schema'}
        if set(doc)!={'signed','signature'} or set(signed)!=required: raise ValueError('schema')
        if signed['product']!='AI Race Engineer' or signed['tag']!=tag or signed['filename']!=PACKAGE: raise ValueError('identity')
        parse_version(tag)
        if type(signed['size']) is not int or not 1<=signed['size']<=100*1024*1024: raise ValueError('size')
        if type(signed['data_schema']) is not int or signed['data_schema']<1: raise ValueError('schema')
        hx=signed['sha256']
        if not isinstance(hx,str) or len(hx)!=64 or any(c not in '0123456789abcdef' for c in hx): raise ValueError('sha256')
        pub=trusted_keys[signed['key_id']]
        if not isinstance(pub,bytes) or len(pub)!=32: raise ValueError('trusted key')
        sig=base64.b64decode(doc['signature'],validate=True)
        if len(sig)!=64: raise ValueError('signature')
        Ed25519PublicKey.from_public_bytes(pub).verify(sig,canonical(signed))
    except (ValueError,TypeError,KeyError,InvalidSignature,UnicodeError) as e:
        raise UpdateSecurityError('Подпись или содержимое манифеста не подтверждены') from e
    return signed
def verify_package(path, signed):
    try:
        with zipfile.ZipFile(path) as z:
            infos=z.infolist(); names=[i.filename for i in infos]
            if len(names)!=len(EXPECTED) or set(names)!=EXPECTED or len(set(names))!=len(names): raise ValueError('members')
            if sum(i.file_size for i in infos)>64*1024*1024: raise ValueError('unpacked size')
            for i in infos:
                if i.is_dir() or i.file_size>32*1024*1024 or i.flag_bits & 1 or ('/' in i.filename or '\\' in i.filename) or (i.create_system==3 and stat.S_ISLNK(i.external_attr>>16)):
                    raise ValueError('unsafe member')
            meta=json.loads(z.read('version.json'))
            if meta.get('product')!='AI Race Engineer' or meta.get('data_schema',1)!=signed['data_schema'] or str(meta.get('version'))!=signed['tag'].lstrip('v'):
                raise ValueError('metadata')
            hashes=meta.get('sha256')
            if not isinstance(hashes,dict) or set(hashes)!=EXPECTED-{'version.json'}: raise ValueError('hash list')
            if any(hashlib.sha256(z.read(n)).hexdigest()!=h for n,h in hashes.items()): raise ValueError('internal hash')
    except (ValueError,TypeError,KeyError,RuntimeError,zipfile.BadZipFile) as e:
        raise UpdateSecurityError('Пакет повреждён или несовместим') from e
def download(repo,tag,asset,folder,runner,exe):
    try:
        r=runner([exe,'release','download',tag,'--repo',repo,'--pattern',asset,'--dir',str(folder),'--clobber'],capture_output=True,timeout=120,check=False)
    except (OSError,subprocess.TimeoutExpired) as e: raise UpdateSecurityError('Скачивание не выполнено') from e
    if r.returncode: raise UpdateSecurityError('Нет доступа к релизу; проверьте gh auth status')
    path=folder/asset
    if not path.is_file() or path.is_symlink(): raise UpdateSecurityError('GitHub не предоставил файл')
    return path
def stage_verified_release(repo,tag,destination,trusted_keys,runner=subprocess.run,which=shutil.which):
    """Output: inert, cryptographically verified .areupdate, not an installed version."""
    repo=validate_repo(repo);parse_version(tag);destination=pathlib.Path(destination)
    exe=which('gh')
    if not exe: raise UpdateSecurityError('Установите GitHub CLI и выполните gh auth login')
    destination.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.are-download-',dir=destination) as td:
        folder=pathlib.Path(td)
        mf=download(repo,tag,MANIFEST,folder,runner,exe)
        if mf.stat().st_size>131072: raise UpdateSecurityError('Слишком большой манифест')
        signed=verify_manifest(mf.read_bytes(),trusted_keys,tag)
        pkg=download(repo,tag,PACKAGE,folder,runner,exe)
        if pkg.stat().st_size!=signed['size']: raise UpdateSecurityError('Неверный размер пакета')
        sha=hashlib.sha256()
        with pkg.open('rb') as f:
            for chunk in iter(lambda:f.read(1024*1024),b''):sha.update(chunk)
        if sha.hexdigest()!=signed['sha256']: raise UpdateSecurityError('Неверная контрольная сумма')
        verify_package(pkg,signed)
        final=destination/(tag+'-'+PACKAGE)
        os.replace(pkg,final)
        return final

# Stable API aliases used by the separately tested safe_install prototype.
MAX_PACKAGE_BYTES = 100 * 1024 * 1024
ALLOWED_MEMBERS = EXPECTED
PACKAGE_NAME = PACKAGE
canonical_json = canonical
validate_update_zip = verify_package
