from zarr_chunk import N,run,check_meta
import random,subprocess
def fail(action,v):
    try:run(action,v)
    except subprocess.CalledProcessError:return
    raise AssertionError('accepted an invalid block')
rng=random.Random(13)
for raw in (bytes(N),b'\xff'*N,b'\x00\x02'*int(N/2),
            b'\x00'*(N-1)+b'\x02',
            bytes(rng.choices([19,103,201],k=N))):
    data=run('pack',raw)
    assert run('unpack',data)==raw
    fail('unpack',data[:len(data)//2])
    fail('unpack',data[:7]+bytes([data[7]^1])+data[8:])
fail('pack',b'abc')
fail('pack',bytes(range(256))*(N//256))
fail('unpack',b'not-a-block')
try: check_meta({})
except ValueError: pass
else: raise AssertionError
print('Synthetic and negative tests passed')
