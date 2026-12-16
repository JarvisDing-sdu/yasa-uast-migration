// 完整度->函数机制->复杂声明与形参调整

typedef int Unary(int);
typedef int (*Fn)(int);
typedef int Row[2];

static inline int inc(int n) {
    return n + 1;
}

static inline int three(int n) {
    (void)n;
    return 3;
}

static inline int apply_decl(Unary op, int n) {
    return op(n);
}

static inline Row *get_row(Row *m, int index) {
    return m + index;
}

static inline int (*get_op(int index))(int) {
    return index ? inc : three;
}

static inline int invoke_group(Fn ops[static 2], int n, int i) {
    return ops[i](n);
}

// 函数类型形参自动调整为函数指针
int function_type_a(int x, int k) {
    return apply_decl(three, x) + k;
}

int function_type_b(int x, int k) {
    return apply_decl(inc, x) + k;
}

// 返回指向数组的指针再选择列
int array_return_a(int x, int k) {
    Row m[2] = {{k, x}, {k, k}};
    return (*get_row(m, 0))[1];
}

int array_return_b(int x, int k) {
    Row m[2] = {{k, x}, {k, k}};
    return (*get_row(m, 1))[1];
}

// 嵌套声明符表示返回函数指针
int return_decl_a(int x, int k) {
    return get_op(0)(x) + k;
}

int return_decl_b(int x, int k) {
    return get_op(k)(x);
}

// 函数指针数组作为带最小长度的形参
int array_op_a(int x, int k) {
    Fn ops[] = {inc, three};
    return invoke_group(ops, x, k);
}

int array_op_b(int x, int k) {
    (void)k;
    Fn ops[] = {inc, three};
    return invoke_group(ops, x, 1);
}
