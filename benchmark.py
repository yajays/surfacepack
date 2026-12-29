"""Reproduce sizes on explicitly listed public uint8 surface label chunks. No scan data bundled."""
from zarr_chunk import raw_chunk,transform
import csv,ctypes as c,ctypes.util,subprocess,pathlib,sys,statistics,time
Path=pathlib.Path
base=Path(__file__).resolve().parent
N=128**3

zs=c.CDLL(ctypes.util.find_library('zstd'))
zs.ZSTD_compress.restype=c.c_size_t
def sp(data,mode):
    start=time.perf_counter()
    out=subprocess.run([str(base/'surfacepack'),mode],input=data,capture_output=True,check=True).stdout
    return out,round(1000*(time.perf_counter()-start),2)
def trial(f):
    v=f.read_bytes()
    if len(v)<16 or int.from_bytes(v[12:16],'little')!=len(v):raise ValueError(f)
    b=raw_chunk(v)
    raw=b
    packed,t1=sp(b,'pack')
    back,t2=sp(packed,'unpack')
    if back!=b:raise ValueError('different after restoration')
    meta=dict(zarr_format=2, chunks=[128]*3, dtype='|u1', order='C',
              compressor=dict(id='blosc',cname='zstd',clevel=3,shuffle=1))
    if raw_chunk(transform('unpack',packed,meta))!=b: raise ValueError('Zarr round trip failed')
    zbuf=c.create_string_buffer(N*2)
    def zstd(level):
        size=zs.ZSTD_compress(zbuf,2*N,raw,N,level)
        assert size<=N*2
        return size
    return len(v),zstd(3),zstd(19),len(packed),t1,t2
def benchmark(folder):
    folder.mkdir(parents=True,exist_ok=True)
    rows=[]
    with (base/'samples.csv').open() as fh:
        for line in csv.DictReader(fh):
            target=folder/line['file']
            if not target.exists():
                if '--fetch' not in sys.argv:raise SystemExit('Missing local sample. Review the data terms before using --fetch.')
                url='https://huggingface.co/buckets/scrollprize/datasets/resolve/'+line['path']
                subprocess.run(['curl','-fsSL','--max-time','75','--max-filesize','3000000','--retry','1','-o',str(target),url],check=True)
            if target.stat().st_size!=int(line['bytes']):raise ValueError('source size changed')
            rows.append([line['file'],*trial(target)])
    with open('results.csv','w') as out:
        writer=csv.writer(out)
        writer.writerow(['block','source','zstd3','zstd19','spk1','pack_ms','unpack_ms'])
        writer.writerows(rows)
    for name in sorted({r[0].split('_')[0] for r in rows})+['all']:
        sub=[r for r in rows if name=='all' or r[0].startswith(name+'_')]
        vals=[sum(r[i] for r in sub) for i in range(1,5)]
        print(name, len(sub), vals, 'savings %', [round(100*(1-vals[-1]/s),2) for s in vals[:-1]],'median ms',[statistics.median(r[i] for r in sub) for i in (5,6)])
if __name__=='__main__':benchmark(Path('cache'))
