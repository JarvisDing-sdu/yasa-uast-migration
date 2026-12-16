// 完整度->名称绑定与分派->普通重载和默认实参

namespace {
inline int pick(int a, int) {
    return a;
}

inline int pick(long, int b) {
    return b;
}

inline int with_default(int a, int b = 9) {
    return a + b;
}

inline int default_from(int a, int b = pick(1L, 7)) {
    return a + 2 * b;
}

struct Options {
    int n;

    explicit Options(int t) : n(t) {
    }
};

inline int scaled(int k, Options o = Options{4}) {
    return o.n + k;
}
} // namespace

// 同名函数由精确参数类型决定
int cx_call_overload_a(int x, int k) {
    return pick(static_cast<long>(x), k);
}

int cx_call_overload_b(int x, int k) {
    return pick(x, k);
}

// 显式给出参数与省略末尾实参
int cx_call_default_a(int x, int k) {
    (void)x;
    return with_default(k);
}

int cx_call_default_b(int x, int k) {
    return with_default(k, x);
}

// 默认表达式本身包含重载调用
int cx_call_default_expr_a(int x, int k) {
    return default_from(k, pick(x, 7));
}

int cx_call_default_expr_b(int x, int k) {
    (void)x;
    return default_from(k);
}

// 默认对象在调用处构造
int cx_call_default_ctor_a(int x, int k) {
    (void)x;
    return scaled(k);
}

int cx_call_default_ctor_b(int x, int k) {
    return scaled(k, Options{x});
}
