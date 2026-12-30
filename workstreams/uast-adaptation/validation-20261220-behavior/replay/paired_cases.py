"""Fixed matrix to test identity and a concrete integer on exactly the same objects."""
from itertools import product

def cases():
    for lang,flavour,d,s in product(('c','cpp'),('equal','zero'),range(3),range(3)):
        name='pair-'+flavour+'-'+str(d)+str(s)+'-'+lang
        codes=[73,73,41] if flavour=='equal' else [0,28,63]
        program=[
            ('extern "C" { ' if lang=='cpp' else '')+
            'char *value_a(void); char *value_b(void); void observe_value(const char *,int); void observe_integer(int,int);'+
            (' }' if lang=='cpp' else ''),
            'struct Item {char *id; int code;};'
        ]
        pointer=lang=='c'
        if pointer:
            program.extend(['void take(struct Item *out,struct Item *in){',
                     '    char *prior=in->id;', '    int n=in->code;',
                     '    in->id=0;', '    in->code=0;',
                     '    out->id=prior;', '    out->code=n;', '}'])
        else:
            program.extend(['void take(Item &out,Item &in){',
                     '    char *prior=in.id;', '    int n=in.code;',
                     '    in.id=0;', '    in.code=0;',
                     '    out.id=prior;', '    out.code=n;', '}'])
        program.append('int main(void){')
        slots=['a','b','c']
        for obj,arg,n in zip(slots,['value_a()','value_b()','0'],codes,strict=True):
            program.append('    struct Item '+obj+'={'+arg+','+str(n)+'};')
        snapshot=slots[s]
        program.append('    struct Item snap='+snapshot+';')
        expected=[]
        def sample(state):
            for k,(label,number) in enumerate(state):
                target=(slots+['snap'])[k]
                program.append('    observe_value('+target+'.id,__LINE__);')
                line=len(program)
                program.append('    observe_integer('+target+'.code,__LINE__);')
                expected.append([line,label,line+1,number])
        initial=list(zip('AB_',codes,strict=True))
        sample(initial)
        arg=lambda k:('&' if pointer else '')+slots[k]
        # Compute the post-state simultaneously. If s==d, clearing the source
        # and then restoring its saved fields leaves the original state intact.
        first=[initial[s] if k==d else ('_',0) if k==s else initial[k] for k in range(3)]
        second=[initial[s] if k==s else ('_',0) if k==d else initial[k] for k in range(3)]
        program.append('    take('+arg(d)+','+arg(s)+');')
        sample([*first,initial[s]])
        program.append('    take('+arg(s)+','+arg(d)+');')
        sample([*second,initial[s]])
        program.append('    snap.code=0;')
        program.append('    snap.id=0;')
        sample([*second,('_',0)])
        program+=['    return 0;','}']
        yield name,lang,'\n'.join(program)+'\n',expected
