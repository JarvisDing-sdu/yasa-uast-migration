// 完整度->预处理与类型选择->多语句宏和可变参数宏

#define PUT(dst, v)                                                                            \
    do {                                                                                       \
        int local_value = (v);                                                                 \
        (dst) = local_value;                                                                   \
    } while (0)
#define APPLY(fn, ...) fn(__VA_ARGS__)
#define FIRST(a, b) ((void)(b), (a))
#define SECOND(a, b) ((void)(a), (b))
#define VALUES(...) ((int[]){__VA_ARGS__})
#define SAFE_MAX(a, b) ((a) > (b) ? (a) : (b))

// do while 宏在 if else 两侧写入
int ce_macro_block_a(int x, int k) {
    int a = k, b = k;
    if (k)
        PUT(a, x);
    else
        PUT(b, k);
    (void)a;
    (void)b;
    return a;
}

int ce_macro_block_b(int x, int k) {
    int a = k, b = k;
    if (k)
        PUT(a, x);
    else
        PUT(b, k);
    (void)a;
    (void)b;
    return b;
}

// 标准可变参数宏透传另一个宏调用
int ce_macro_variadic_a(int x, int k) {
    return APPLY(SECOND, x, k);
}

int ce_macro_variadic_b(int x, int k) {
    return APPLY(FIRST, x, k);
}

// 宏展开为复合字面量再动态取值
int ce_macro_init_a(int x, int k) {
    int *a = VALUES(x, k, 9);
    return a[1];
}

int ce_macro_init_b(int x, int k) {
    int *a = VALUES(x, k, 9);
    return a[k];
}

// 同一宏在比较边界两侧的输出
int ce_macro_max_a(int x, int k) {
    return SAFE_MAX(x, k + 4);
}

int ce_macro_max_b(int x, int k) {
    return SAFE_MAX(x, k);
}
