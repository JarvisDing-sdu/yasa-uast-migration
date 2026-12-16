#include "c_api.h"
static int counter;

static int local_select(int a, int b) {
    (void)b;
    return a;
}

vf_point vf_swap(vf_point p) {
    return (vf_point){p.second, p.first};
}

void vf_split(int left, int right, int *first, int *second) {
    *first = left;
    *second = right;
}

int vf_apply(vf_callback callback, int a, int b) {
    return callback(a, b);
}

void vf_write(vf_writer callback, void *context, int n) {
    callback(context, n);
}

int vf_select_c(int a, int b) {
    return local_select(a, b);
}

int vf_external_count(int delta) {
    int prior = counter;
    counter += delta;
    return prior;
}

void vf_reset_count(int value) {
    counter = value;
}

int vf_read_count(void) {
    return counter;
}
