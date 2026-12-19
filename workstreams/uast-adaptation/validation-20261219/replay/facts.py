"""Re-extract small reference AST fragments using the same database flags."""
import json, shlex, subprocess
from look import D

cases = [
    ('haru','/hpdf_page_operator.c','HPDF_Page_SetLineWidth'),
    ('xlsx','/format.c','format_set_font_size'),
    ('zxing','/BitArray.cpp','ZXing::AppendBit'),
    ('zxing','/BitArray.cpp','ZXing::IndexOf'),
    ('zxing','/Barcode.cpp','Matrix::set'),
    ('geographic','/Geodesic.cpp','Math::pi'),
    ('geographic','/GeoCoords.cpp','GeoCoords::Reset'),
    ('recast','/RecastContour.cpp','rcIntArray::operator[]'),
    ('recast','/RecastContour.cpp','rcVectorBase::operator[]'),
    ('taglib','/tag.cpp','TagLib::List::contains'),
    ('bullet','/btSimpleBroadphase.cpp','btBroadphaseInterface'),
]
for p,source,expr in cases:
    db = json.loads((D/(p+'-build')/'compile_commands.json').read_text())
    record, = [row for row in db if row['file'].endswith(source)]
    args = shlex.split(record['command'])
    if '-o' in args:
        i = args.index('-o')
        del args[i:i+2]
    args.remove('-c')
    args.extend(['-fsyntax-only','-Xclang','-ast-dump','-Xclang','-ast-dump-filter='+expr])
    t = subprocess.run(args,cwd=record['directory'],capture_output=True,check=True,text=True)
    assert t.stdout.strip(), expr
    dest = D/'facts'/(p+'-'+expr.replace('::','_').replace('[]','_index')+'.txt')
    dest.parent.mkdir(exist_ok=True)
    dest.write_text(t.stdout)
    print(expr,len(t.stdout.splitlines()))
