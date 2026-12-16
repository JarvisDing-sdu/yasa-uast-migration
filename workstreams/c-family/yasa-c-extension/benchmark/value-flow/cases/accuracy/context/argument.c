// 准确度->调用上下文->实参位置

static inline int get_left(int a, int b) {
    (void)b;
    return a;
}

static inline int flipped(int a, int b) {
    return get_left(b, a);
}

static inline int same_slot(int a, int b, int i) {
    return i ? a : b;
}

static inline int sum2(int a, int b) {
    return a + b;
}

// 同一形参接收不同位置的实参
int args_a(int x, int k) {
    return get_left(x, k);
}

int args_b(int x, int k) {
    return get_left(k, x);
}

// 嵌套调用对调参数
int reverse_call_a(int x, int k) {
    return flipped(x, k);
}

int reverse_call_b(int x, int k) {
    return flipped(k, x);
}

// 参数决定从哪一槽返回
int dispatch_arg_a(int x, int k) {
    return same_slot(x, k, k);
}

int dispatch_arg_b(int x, int k) {
    return same_slot(x, k, 0);
}

// 一个调用的返回值作为另一个调用的实参
int nested_return_a(int x, int k) {
    return get_left(k, sum2(x, k));
}

int nested_return_b(int x, int k) {
    return get_left(sum2(x, k), k);
}
