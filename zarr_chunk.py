"""Build cold storage copies of individual supported Zarr v2 label chunks."""
import argparse
import ctypes as c
import ctypes.util
import json
from pathlib import Path
import subprocess
EXE=Path(__file__).resolve().with_name("surfacepack")
N=128**3
lib=c.CDLL(ctypes.util.find_library('blosc'))
def check_meta(meta):
    comp=meta.get("compressor") or {}
    if not (meta.get('zarr_format')==2 and meta.get('chunks')==[128]*3 and
            meta.get('dtype')=='|u1' and meta.get('order')=='C' and
            meta.get('filters') in (None,[]) and comp.get('id')=='blosc' and
            comp.get('cname')=='zstd' and comp.get('clevel') in range(10) and
            comp.get('shuffle') in (0,1,2) and comp.get('blocksize',0)==0):
        raise ValueError('unsupported array metadata')
    return comp
def raw_chunk(encoded):
    size=c.c_size_t()
    if (len(encoded)<16 or lib.blosc_cbuffer_validate(encoded,c.c_size_t(len(encoded)),c.byref(size))!=0
            or size.value!=N):
        raise ValueError('invalid Blosc header or unexpected chunk size')
    raw=c.create_string_buffer(N)
    if lib.blosc_decompress_ctx(encoded,raw,c.c_size_t(N),1)!=N:
        raise ValueError('invalid chunk')
    return raw.raw
def run(action,data):
    return subprocess.run([str(EXE),action],input=data,capture_output=True,check=True).stdout
def transform(action,source,meta):
    comp=check_meta(meta)
    if action=='pack':
        raw=raw_chunk(source)
        packed=run('pack',raw)
        if run('unpack',packed)!=raw:raise ValueError('verification failed')
        return packed
    if action!='unpack': raise ValueError('unknown action')
    raw=run('unpack',source)
    dest=c.create_string_buffer(N+16)
    length=lib.blosc_compress_ctx(comp['clevel'],comp['shuffle'],c.c_size_t(1),c.c_size_t(N),
        raw,dest,c.c_size_t(N+16),b'zstd',c.c_size_t(0),1)
    if length<=0:raise ValueError('Blosc compression error')
    out=dest.raw[:length]
    if raw_chunk(out)!=raw:raise ValueError('restoration failed')
    return out
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('action',choices=['pack','unpack'])
    for name in ['metadata','input','output']:ap.add_argument(name,type=Path)
    a=ap.parse_args()
    if a.input.stat().st_size>2*N:raise ValueError('unexpected input size')
    result=transform(a.action,a.input.read_bytes(),json.loads(a.metadata.read_text()))
    with a.output.open('xb') as f:f.write(result)
