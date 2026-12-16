// 完整度->预处理与类型选择->_Generic 的控制表达式和选择结果

static inline int take_first(int a, int b) {
    (void)b;
    return a;
}

static inline int take_last(int a, int b) {
    (void)a;
    return b;
}

#define WHICH(t) _Generic((t), int: take_first, default: take_last)
#define DATA(p) _Generic((p), int *: take_first, const int *: take_last)

// 泛型选择的结果继续作为函数调用
int ce_generic_func_a(int x, int k) {
    return WHICH(x)(x, k);
}

int ce_generic_func_b(int x, int k) {
    return WHICH((long)x)(x, k);
}

// 指针所指对象的 const 决定匹配函数
int ce_generic_pointee_a(int x, int k) {
    int *p = &x;
    const int *q = p;
    (void)q;
    return DATA(p)(x, k);
}

int ce_generic_pointee_b(int x, int k) {
    int *p = &x;
    const int *q = p;
    (void)q;
    return DATA(q)(x, k);
}

// 泛型选择结果作为赋值左侧
int ce_generic_lvalue_a(int x, int k) {
    int a = k, b = k;
    _Generic((x), int: a, default: b) = x;
    (void)a;
    (void)b;
    return b;
}

int ce_generic_lvalue_b(int x, int k) {
    int a = k, b = k;
    _Generic((x), int: a, default: b) = x;
    (void)a;
    (void)b;
    return a;
}

// 未选中的泛型关联表达式不执行赋值
int ce_generic_side_a(int x, int k) {
    int v = k;
    _Generic((x), int: (v = x), default: 0);
    return v;
}

int ce_generic_side_b(int x, int k) {
    int v = k;
    (void)_Generic((x), int: 1, default: (v = x));
    return v;
}
