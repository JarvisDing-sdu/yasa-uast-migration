// 完整度->回调与调用约定->复杂声明符和工厂函数

typedef int Fn(int, int);
typedef Fn *Operation;
typedef Operation (*Factory)(int);

static inline int left(int a, int b) {
    (void)b;
    return a;
}

static inline int right(int a, int b) {
    (void)a;
    return b;
}

static inline Fn *select_fn(int n) {
    return n ? left : right;
}

static inline int (*factory(int n))(int, int) {
    return n ? right : left;
}

static inline int invoke(Fn callback, int a, int b) {
    return (*callback)(a, b);
}

// 函数类型别名作为形参时调整为函数指针
int ce_fn_object_a(int x, int k) {
    Fn *f = k ? left : right;
    (void)f;
    return invoke(right, x, k);
}

int ce_fn_object_b(int x, int k) {
    Fn *f = k ? left : right;
    (void)f;
    return invoke(f, x, k);
}

// 复杂返回声明符产生可调用函数指针
int ce_fn_raw_a(int x, int k) {
    return factory(0)(x, k);
}

int ce_fn_raw_b(int x, int k) {
    return factory(1)(x, k);
}

// 工厂函数指针数组的两层间接调用
int ce_fn_factories_a(int x, int k) {
    Factory factories[] = {select_fn, factory};
    return factories[1](1)(x, k);
}

int ce_fn_factories_b(int x, int k) {
    Factory factories[] = {select_fn, factory};
    return factories[0](1)(x, k);
}

// 通过指向函数指针的指针替换回调
int ce_fn_ref_a(int x, int k) {
    Operation op = left;
    Operation *slot = &op;
    Operation prior = op;
    *slot = right;
    (void)prior;
    return prior(x, k);
}

int ce_fn_ref_b(int x, int k) {
    Operation op = left;
    Operation *slot = &op;
    Operation prior = op;
    *slot = right;
    (void)prior;
    return op(x, k);
}
