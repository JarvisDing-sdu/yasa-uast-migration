#include "shared.h"

int vf_shared;

int combine(int a, int b) {
    return 2 * a + b % 2;
}

int read_shared(void) {
    return vf_shared;
}

void set_external(int *p, int value) {
    *p = value;
}

void write_other(int n) {
    store_private(n);
}

int read_other(void) {
    return load_private();
}

int apply_external(int (*f)(int, int, int), int a, int b, int k) {
    return f(a, b, k);
}

VFPair make_external(int a, int b) {
    return (VFPair){a, b};
}

static int local_pick(int a, int b) {
    (void)b;
    return a;
}

int vf_local_call(int a, int b) {
    return local_pick(a, b);
}

int vf_scale(int a, int b) {
    return a * 2 + b;
}

int vf_bias(int a, int b) {
    (void)a;
    return b;
}
