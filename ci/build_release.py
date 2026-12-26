"""Build and sign GitHub Release from reviewed source. Requires repo Actions secret.

Never logs or stores the private key in the repository or release files.
"""
import base64, hashlib, io, json, os, pathlib, sys, zipfile
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

ROOT=pathlib.Path(__file__).resolve().parents[1]
CLIENT=ROOT/'client';APP=ROOT/'app'
sys.path.insert(0,str(CLIENT))
import update_crypto as c

def main():
    # The approved 0.9.0 workflow stages ephemeral production metadata.
    # Never overwrite the signed 0.8.4 baseline app/version.json.
    is_094 = os.environ.get('ARE_RELEASE_094_STAGED') == '1'
    is_093 = os.environ.get('ARE_RELEASE_093_STAGED') == '1'
    is_092 = os.environ.get('ARE_RELEASE_092_STAGED') == '1'
    is_091 = os.environ.get('ARE_RELEASE_091_STAGED') == '1'
    is_090 = os.environ.get('ARE_RELEASE_090_STAGED') == '1'
    if sum((is_090, is_091, is_092, is_093, is_094)) > 1:
        raise RuntimeError('Conflicting staged release flags')
    if is_094:
        from preflight_release_094 import stage_manifest
        manifest_path = stage_manifest(ROOT)
    elif is_093:
        from preflight_release_093 import stage_manifest
        manifest_path = stage_manifest(ROOT)
    elif is_092:
        from preflight_release_092 import stage_manifest
        manifest_path = stage_manifest(ROOT)
    elif is_091:
        from preflight_release_091 import stage_manifest
        manifest_path = stage_manifest(ROOT)
    elif is_090:
        from preflight_release_090 import stage_manifest
        manifest_path = stage_manifest(ROOT)
    else:
        manifest_path = APP/'version.json'
    meta=json.loads(manifest_path.read_text('utf-8'))
    # v0.9 must not ship a green *Preview* as a full production release.
    # Check before any output directories, signed bytes, or secrets are used.
    if is_090 or not (is_091 or is_092 or is_093 or is_094):
        from guard_090_release import assert_release_ready
        assert_release_ready(ROOT, meta)
    out=ROOT/'out';out.mkdir(parents=True,exist_ok=True)
    protocol=meta.get('bundle_protocol',1)
    app_names=(set(c.APP_FILES)-{'version.json'}) if protocol==1 else set(meta['sha256'])
    if protocol not in (1,2) or (protocol==2 and (not c.APP_FILES-{'version.json'} <= app_names or not all(c.safe_app_member(n) for n in app_names))):raise RuntimeError('invalid package protocol/members')
    if is_090 or is_091 or is_092 or is_093 or is_094:
        if is_092 or is_093 or is_094:
            from preflight_release_092 import release_member_bytes
        else:
            from preflight_release_090 import release_member_bytes
        app={name:release_member_bytes(ROOT,name) for name in app_names}
    else:
        app={name:(APP/name).read_bytes() for name in app_names}
    if meta['product']!='AI Race Engineer' or meta.get('data_schema',1)!=1:raise RuntimeError('invalid app metadata')
    if set(meta['sha256'])!=set(app):raise RuntimeError('invalid hash list')
    if any(hashlib.sha256(b).hexdigest()!=meta['sha256'][n] for n,b in app.items()):raise RuntimeError('app source hashes mismatch')
    version=meta['version'];tag='v'+version
    if not __import__('re').fullmatch(r'v(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)',tag):raise RuntimeError('version')
    app['version.json']=manifest_path.read_bytes()
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for n in sorted(app):z.writestr(n,app[n])
    files={'app.areupdate':b.getvalue()}
    for name in c.BUNDLE_FILES-{'app.areupdate'}:files[name]=(CLIENT/name).read_bytes()
    with zipfile.ZipFile(out/c.ASSET,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for n in sorted(files):z.writestr(n,files[n])
    payload=out/c.ASSET
    raw=os.environ.get('ARE_RELEASE_SIGNING_KEY_B64')
    if not raw:raise RuntimeError('Release signing key secret is missing')
    private=base64.b64decode(raw,validate=True)
    if len(private)!=32:raise RuntimeError('Incorrect signing key length')
    key=Ed25519PrivateKey.from_private_bytes(private)
    expected=json.loads((ROOT/'keys'/'release-public.json').read_text('utf-8'))['primary']
    actual=base64.b64encode(key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)).decode()
    if expected!=actual:raise RuntimeError('Signing key and registered public key mismatch')
    signed={'product':'AI Race Engineer','tag':tag,'filename':c.ASSET,'sha256':c.sha256(payload),'size':payload.stat().st_size,'key_id':'primary','data_schema':1,'min_manager':'1.5' if protocol==1 else c.MANAGER_VERSION}
    if protocol==2:
        signed.update(bundle_protocol=2,app_members=sorted(app),manager_members=sorted(files))
    sig=base64.b64encode(key.sign(c.canonical(signed))).decode()
    doc={'signed':signed,'signature':sig}
    (out/c.MANIFEST).write_text(json.dumps(doc,ensure_ascii=False,indent=2),encoding='utf-8')
    result=c.validate_bundle(payload,(out/c.MANIFEST).read_bytes(),{'primary':base64.b64decode(actual)},tag)
    assert result['signed']['tag']==tag
    print('SIGNED_RELEASE_OK:',tag,'size:',signed['size'])
if __name__=='__main__':main()
