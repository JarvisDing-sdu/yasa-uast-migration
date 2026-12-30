// 完整度->预处理->多层展开

#define VF_CAT_I(a, b) a##b
#define VF_CAT(a, b) VF_CAT_I(a, b)
#define VF_INDEX 1
#define VF_TEXT(token) #token
#define VF_VALUE(token) ((token) + 1)
#define VF_PREP(v) ((v) + 1)
#define VF_TWICE(op, n) op(op(n))
#define VF_VAR(first, ...) (__VA_ARGS__)

// 两层宏展开后拼接标识符
int paste_name_a(int x, int k) {
    int name0 = k, name1 = x;
    (void)name0;
    (void)name1;
    return VF_CAT(name, 0);
}

int paste_name_b(int x, int k) {
    int name0 = k, name1 = x;
    (void)name0;
    (void)name1;
    return VF_CAT(name, VF_INDEX);
}

// 宏实参求值与字符串化
int stringify_a(int x, int k) {
    return VF_VALUE(x) + k;
}

int stringify_b(int x, int k) {
    (void)x;
    return (int)sizeof(VF_TEXT(x)) + k;
}

// 函数式宏接收另一个宏作为参数
int nested_macro_a(int x, int k) {
    return VF_TWICE(VF_PREP, x) + k;
}

int nested_macro_b(int x, int k) {
    (void)x;
    return VF_TWICE(VF_PREP, k);
}

// 变参宏忽略固定参数
int variadic_macro_a(int x, int k) {
    (void)x;
    return VF_VAR(x, k);
}

int variadic_macro_b(int x, int k) {
    (void)k;
    return VF_VAR(k, x);
}
