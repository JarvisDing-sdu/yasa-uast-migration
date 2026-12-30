#ifndef VALUE_FLOW_SHARED_H
#define VALUE_FLOW_SHARED_H

typedef struct {
    int a, b;
} VFPair;

extern int vf_shared;
int combine(int a, int b);
int read_shared(void);
void set_external(int *p, int value);

static inline int pick(int first, int second, int k) {
    return k ? first : second;
}

static int private_value;

static inline void store_private(int n) {
    private_value = n;
}

static inline int load_private(void) {
    return private_value;
}

void write_other(int n);
int read_other(void);
int apply_external(int (*f)(int, int, int), int a, int b, int k);
VFPair make_external(int a, int b);
#define VF_COMBINE(a, b) combine((a), (b))

// The public header deliberately leaves the state representation in bridge.c.
typedef struct VFState VFState;
VFState *vf_begin(int initial);
int vf_total(const VFState *state);
int vf_steps(const VFState *state);
void vf_push(VFState *state, int value);
void vf_clear(VFState *state);

typedef int (*VFMap)(int, int);
typedef int (*VFFold)(int, int);
int vf_map_sum(const int *values, int count, VFMap fn, int bias);
int vf_fold_pair(int a, int b, VFFold fn);
VFMap vf_get_transform(int which);
int vf_scale(int a, int b);
int vf_bias(int a, int b);
int vf_bridge_call(int a, int b);
int vf_bridge_left(int a, int b);
void vf_bridge_write(int value);
int vf_local_call(int a, int b);
int vf_other_call(int a, int b);
#endif
