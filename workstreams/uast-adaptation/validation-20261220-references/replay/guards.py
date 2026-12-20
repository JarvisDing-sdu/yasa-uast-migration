"""Do not confuse evaluating each argument once with finding the right receiver."""
from probes import emit

def guards():
    for name,guard,expected in (('or','x|0',1),('xor','x^1',0),('mask','x&1',1)):
        for form in ('int','bool'):
            yield emit(name+'-guard-'+form,'cpp',f"""
                int a[]={{17,21,29}}, i=0, j=1, x=1;
                choose({guard},a[i++],a[j++])=72;
                1 | i
                2 | j
                {72 if expected else 17} | a[0]
                {21 if expected else 72} | a[1]
                29 | a[2]
            """,f'int &choose({form} k,int &x,int &y){{return k ? x : y;}}')
    for index,binding in enumerate(['int &live=choose(argc,a[i++],a[j++]); live=77;',
                                    'choose(argc,a[i++],a[j++])=77;',
                                    'choose(argc,a[i++],a[j++])+=77;']):
        name,lang,code,readings=emit(f'unresolved-{index}','cpp',f"""
            (void)argv;
            int a[]={{17,21,29}},i=0,j=1;
            {binding}
            1 | i
            2 | j
            29 | a[2]
        """,'int &choose(int k,int &x,int &y){return k ? x : y;}')
        # Only assert invariants common to all argc values, not the chosen element.
        yield name,lang,code.replace('int main(void)','int main(int argc, char **argv)'),readings
    for lang in ('c','cpp'):
        for expr,label in [('+d','plus'),('+(+d)','twice')]:
            yield emit('materialize-'+label,lang,f"""
                int d=19;
                int n={expr};
                d=7;
                19 | n
                7 | d
            """)
    yield emit('copy-across-update','cpp',"""
        int a[2]={37,45},i=0;
        const int &saved=+f(a[i++]);
        f(a[0])+=8;
        1 | i
        37 | saved
        45 | a[0]
        45 | a[1]
    """,'int &f(int &t){return t;}')
