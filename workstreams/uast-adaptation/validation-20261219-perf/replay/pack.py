from pathlib import Path
import json,sys,os,re
from compression import zstd
if not __debug__:
 raise RuntimeError('Enable assertions before checking temporary exports')
root=Path(os.environ['D']).resolve()
assert root.is_relative_to(Path('/tmp')) and root != Path('/tmp')
run=sys.argv[1]
assert re.fullmatch('[A-Za-z0-9_-]+', run)
for p in sys.argv[2:]:
 assert re.fullmatch('[a-z0-9]+',p)
 folder=root/run/p
 assert folder.resolve()==folder
 hashes=json.loads(folder.with_suffix('.hashes.json').read_bytes())
 audit=json.loads(folder.with_suffix('.audit.json').read_bytes())
 rows=json.loads((folder/'manifest.json').read_bytes())['results']
 assert len(hashes)==len(rows)==audit['inputs_verified']
 size=0
 for r in rows:
  eid=r['entryId']; file=folder/r['output']
  assert eid in hashes and re.fullmatch('[0-9a-f]{64}',eid) and file==folder/(eid+'.json') and not file.is_symlink()
  sent=file.with_suffix('.json.zst')
  if not file.exists() and sent.exists():continue
  assert hashes[eid]['bytes']==file.stat().st_size
  data=file.read_bytes()
  if sent.exists():
   assert not sent.is_symlink() and sent.stat().st_size==0
   sent.write_bytes(zstd.compress(data,level=1))
  else:
   with sent.open('xb') as out:
    out.write(zstd.compress(data,level=1))
  assert data==zstd.decompress(sent.read_bytes())
  size+=len(data)-sent.stat().st_size
  file.unlink()
 print('packed',run,p,len(rows),size//2**20,'MiB saved',flush=True)
