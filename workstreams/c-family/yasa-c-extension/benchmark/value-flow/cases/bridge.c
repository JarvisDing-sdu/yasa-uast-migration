#include "shared.h"

struct VFState {
    int total, steps;
};

VFState *vf_begin(int initial) {
    static VFState state;
    state = (VFState){initial, 0};
    return &state;
}

int vf_total(const VFState *state) {
    return state->total;
}

int vf_steps(const VFState *state) {
    return state->steps;
}

void vf_push(VFState *state, int value) {
    state->total += value;
    ++state->steps;
}

void vf_clear(VFState *state) {
    *state = (VFState){0};
}

int vf_map_sum(const int *values, int count, VFMap fn, int bias) {
    int total = 0;
    for (int i = 0; i < count; ++i)
        total += fn(values[i], bias);
    return total;
}

int vf_fold_pair(int a, int b, VFFold fn) {
    return fn(a, b);
}

VFMap vf_get_transform(int which) {
    return which ? vf_scale : vf_bias;
}

int vf_bridge_call(int a, int b) {
    return combine(b, a);
}

int vf_bridge_left(int a, int b) {
    VFPair p = make_external(a, b);
    return p.a;
}

void vf_bridge_write(int value) {
    set_external(&vf_shared, value);
}

// This intentionally shares its spelling, but not its linkage, with helper.c.
static int local_pick(int a, int b) {
    (void)a;
    return b;
}

int vf_other_call(int a, int b) {
    return local_pick(a, b);
}
