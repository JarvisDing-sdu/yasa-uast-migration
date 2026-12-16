// 准确度->调用上下文->栈帧隔离

static inline int frame(int n, int value, int depth) {
    int local = value;
    if (depth) {
        int inner = frame(n, n, depth - 1);
        return local + inner;
    }
    return local;
}

static inline int update_local(int n, int *dst) {
    int previous = *dst;
    *dst = n;
    return previous;
}

static inline int trace_path(int d, int x, int k) {
    if (!d)
        return k;
    int slot = x;
    int next = trace_path(d - 1, k, k);
    return d == 2 ? slot : next;
}

static inline int add_bias(int a, int b) {
    return a + b;
}

static inline int chain_one(int n) {
    return add_bias(n, 1);
}

static inline int chain_two(int n) {
    return add_bias(2, n);
}

// 递归返回后读取调用层局部量
int outer_frame_a(int x, int k) {
    return frame(k, x, 2);
}

int outer_frame_b(int x, int k) {
    (void)x;
    return frame(k, k, 2);
}

// 第二次调用返回第一次写入的旧值
int write_previous_a(int x, int k) {
    int dst = k;
    (void)update_local(x, &dst);
    int prev = update_local(k, &dst);
    (void)prev;
    return dst;
}

int write_previous_b(int x, int k) {
    int dst = k;
    (void)update_local(x, &dst);
    int prev = update_local(k, &dst);
    (void)prev;
    return prev;
}

// 递归局部对象随栈帧区分
int stack_depth_a(int x, int k) {
    return trace_path(2, x, k);
}

int stack_depth_b(int x, int k) {
    return trace_path(1, x, k);
}

// 两个包装函数复用共同的底层函数
int diamond_a(int x, int k) {
    int a = chain_one(x);
    int b = chain_two(k);
    (void)a;
    (void)b;
    return b;
}

int diamond_b(int x, int k) {
    int a = chain_one(x);
    int b = chain_two(k);
    (void)a;
    (void)b;
    return a;
}
