// 完整度->函数机制->间接调度组合

typedef struct {
    int scale;
    int bias;
} Options;

typedef int (*Transform)(const Options *, int);

static inline int transform(const Options *p, int v) {
    return p->scale * v + p->bias;
}

static inline int constant(const Options *p, int v) {
    (void)v;
    return p->bias;
}

static inline void swap_ops(Transform *a, Transform *b) {
    Transform t = *a;
    *a = *b;
    *b = t;
}

// 通过二级指针交换函数指针
int fn_swap_a(int x, int k) {
    Options cfg = {1, k};
    Transform a = transform, b = constant;
    swap_ops(&a, &b);
    return a(&cfg, x);
}

int fn_swap_b(int x, int k) {
    Options cfg = {1, k};
    Transform a = transform, b = constant;
    swap_ops(&a, &b);
    return b(&cfg, x);
}

// 相同函数指针配合不同上下文对象
int fn_context_a(int x, int k) {
    Options cfg[2] = {{0, k}, {1, k}};
    Transform op = transform;
    return op(&cfg[1], x);
}

int fn_context_b(int x, int k) {
    Options cfg[2] = {{0, k}, {1, k}};
    Transform op = transform;
    return op(&cfg[0], x);
}

// 顺序组合两个回调的结果
int fn_pipeline_a(int x, int k) {
    Options cfg = {1, k};
    Transform ops[2] = {transform, constant};
    int a = ops[0](&cfg, x);
    int b = ops[1](&cfg, a);
    (void)b;
    return a;
}

int fn_pipeline_b(int x, int k) {
    Options cfg = {1, k};
    Transform ops[2] = {transform, constant};
    int a = ops[0](&cfg, x);
    int b = ops[1](&cfg, a);
    (void)b;
    return b;
}

// 记录内保存不同的操作表
int virtual_table_a(int x, int k) {
    struct Entry {
        Transform run;
        Options cfg;
    } v[] = {{constant, {1, k}}, {transform, {1, k}}};
    struct Entry *p = &v[k];
    return k ? 0 : p->run(&p->cfg, x);
}

int virtual_table_b(int x, int k) {
    struct Entry {
        Transform run;
        Options cfg;
    } v[] = {{constant, {1, k}}, {transform, {1, k}}};
    struct Entry *p = &v[k];
    return p->run(&p->cfg, x);
}
