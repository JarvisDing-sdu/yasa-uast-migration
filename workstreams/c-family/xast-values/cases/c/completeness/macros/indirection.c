// 完整度->预处理与类型选择->二次展开与函数名隐藏

#define JOIN_RAW(a, b) a##b
#define JOIN(a, b) JOIN_RAW(a, b)
#define WHICH_NAME left
#define VALUE 2
#define STR_RAW(a) #a
#define STR(a) STR_RAW(a)
#define ACTION(name) JOIN(keep_, name)

static inline int keep_left(int a, int b) {
    (void)b;
    return a;
}

static inline int keep_right(int a, int b) {
    (void)a;
    return b;
}

static inline int select_number(int a, int b) {
    (void)b;
    return a;
}

#define select_number(a, b) keep_right((a), (b))

// 宏参数预展开后参与拼接
int ce_macro_double_a(int x, int k) {
    return ACTION(right)(x, k);
}

int ce_macro_double_b(int x, int k) {
    return ACTION(WHICH_NAME)(x, k);
}

// 一次和二次字符串化得到不同长度
int ce_macro_literal_a(int x, int k) {
    int v = sizeof STR(VALUE) < sizeof STR_RAW(VALUE);
    return v ? k : x;
}

int ce_macro_literal_b(int x, int k) {
    int v = sizeof STR(VALUE) < sizeof STR_RAW(VALUE);
    return v ? x : k;
}

// 函数名加括号阻止函数式宏展开
int ce_macro_hide_a(int x, int k) {
    return select_number(x, k);
}

int ce_macro_hide_b(int x, int k) {
    return (select_number)(x, k);
}

// 同名函数式宏不影响函数地址
int ce_macro_ptr_a(int x, int k) {
    int (*callback)(int, int) = select_number;
    (void)callback;
    return callback(x, k);
}

int ce_macro_ptr_b(int x, int k) {
    int (*callback)(int, int) = select_number;
    (void)callback;
    return select_number(x, k);
}
