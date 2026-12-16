// 完整度->函数机制->间接调用

static inline int first(int a, int b) {
    (void)b;
    return a;
}

static inline int second(int a, int b) {
    (void)a;
    return b;
}

typedef int (*Operation)(int, int);

static inline int apply(Operation f, int x, int k) {
    return f(x, k);
}

static inline Operation choose(int n) {
    return n ? first : second;
}

// 回调选择实参
int callback_a(int x, int k) {
    return apply(second, x, k);
}

int callback_b(int x, int k) {
    return apply(first, x, k);
}

// 函数指针表
int table_a(int x, int k) {
    Operation ops[] = {second, first};
    return ops[k](x, k);
}

int table_b(int x, int k) {
    Operation ops[] = {second, first};
    return ops[0](x, k);
}

// 返回函数指针后立即调用
int factory_op_a(int x, int k) {
    return choose(k)(x, k);
}

int factory_op_b(int x, int k) {
    return choose(0)(x, k);
}

// 从结构体成员取得函数指针
int op_member_a(int x, int k) {
    struct Ops {
        Operation f, g;
    } ops = {second, first};

    return ops.f(x, k);
}

int op_member_b(int x, int k) {
    struct Ops {
        Operation f, g;
    } ops = {second, first};

    return ops.g(x, k);
}
