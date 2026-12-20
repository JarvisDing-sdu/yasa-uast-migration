"""A stricter explanation of the 15 single/batch differences without dropping nodes."""
import argparse
from pathlib import Path
from collections import Counter
from compression import zstd
import re
from readback import obj, save, sha

roles=b'id|clangDeclarationId|declarationId|declaration|selected|declared|specializationDeclId|clangAutomaticDestructor|inheritedFrom'
times=re.compile(rb'(?<!\\)"(nativeAttemptMs|fallbackMs|totalMs)":\d+')


def normalize(payload, include_alias):
    names=roles+(b'|typeAliasDeclId' if include_alias else b'')
    cells=re.compile(rb'(?<!\\)"('+names+rb')":"(0x[0-9a-f]+)"')
    address={}
    counts=Counter()
    def change(m):
        if m[2]==b'0x0':return m[0]
        counts[m[1].decode()]+=1
        number=address.setdefault(m[2],len(address)+1)
        return b'"'+m[1]+b'":"@'+str(number).encode()+b'"'
    text=times.sub(rb'"\1":0',cells.sub(change,payload))
    return dict(hash=sha(text),idCount=len(address),roles=dict(counts))


def check(work,batch='refs10'):
    result=[]
    for project in ('qhull','glog'):
        rows=obj(work/'review'/(batch+'-structure-'+project+'.json'))
        for r in rows:
            assert r['match'] and not r['changes'] and r['bulk']!=r['single']
            proof=[]
            for key,folder,saved in zip(('bulk','single'),('','single'),r['proof'],strict=True):
                name=work/batch/folder/project/(r['entry']+'.json.zst')
                data=zstd.decompress(name.read_bytes())
                assert normalize(data,False)['hash']==r[key]
                full=normalize(data,True)
                assert saved==dict(**full,removed=0,occurrences={})
                assert full['roles']['typeAliasDeclId']>0
                proof.append(full)
            assert proof[0]==proof[1],r['file']
            result.append(dict(entry=r['entry'],file=r['file'],previous=[r['bulk'],r['single']],**proof[0]))
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--batch',choices=['refs10','refs11'],default='refs10')
    a=p.parse_args()
    data=check(a.work,a.batch)
    print(len(data),'equal pairs,',sum(x['roles']['typeAliasDeclId'] for x in data),'alias references')
    save(a.out,data)
