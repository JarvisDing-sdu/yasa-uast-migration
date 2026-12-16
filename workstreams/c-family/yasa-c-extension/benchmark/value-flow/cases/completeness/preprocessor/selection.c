// 完整度->预处理->宏选择和条件编译

#define LEFT(a, b) (a)
#define RIGHT(a, b) (b)
#ifndef USE_FIRST
#error "Define USE_FIRST to 0 or 1"
#endif
#if USE_FIRST
#define SELECT LEFT
#else
#define SELECT RIGHT
#endif

// 宏参数取舍
int macro_a(int x, int k) {
    return LEFT(x, k) + k;
}

int macro_b(int x, int k) {
    (void)x;
    return RIGHT(x, k) + k;
}

// 条件编译 USE_FIRST 两种配置
int config_a(int x, int k) {
    (void)x;
    (void)k;
    return SELECT(x, k);
}

int config_b(int x, int k) {
    (void)x;
    (void)k;
    return SELECT(k, x);
}

// 通过 defined 分支选择宏实参
int defined_guard_a(int x, int k) {
#if defined(LEFT) && !defined(RIGHT)
    return x;
#else
    (void)x;
    return k;
#endif
}

int defined_guard_b(int x, int k) {
#if defined(LEFT) && defined(RIGHT)
    (void)k;
    return x;
#else
    return k;
#endif
}
