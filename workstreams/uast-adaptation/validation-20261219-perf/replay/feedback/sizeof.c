int next(int);
void dimensions(int n, int (*rows)[n]) {
    (void) sizeof(int[next(1)]);
    (void) sizeof(int[next(2)][next(3)]);
    (void) sizeof(int[2][next(4)]);
    (void) sizeof *rows++;
    (void) sizeof(next(5));
    (void) sizeof(int (*)[next(6)]);
    (void) __alignof__(next(7));
    (void) _Alignof(int[next(8)]);
    typedef int Row[next(9)];
    (void) sizeof(Row);
    (void) sizeof(Row[next(10)]);
}
