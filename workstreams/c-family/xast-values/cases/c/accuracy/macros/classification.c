// 准确度->预处理与类型选择->表达式类型和数组调整

#define SIGNATURE(v) _Generic((v), unsigned int: 0, int: 1, default: 2)
#define IS_ARRAY_ADDRESS(v) _Generic(&(v), int (*)[2]: 1, default: 0)
typedef int Row[2];

static inline int parameter_adjusted(int v[2]) {
    return _Generic(&v, int **: 1, default: 0);
}

// 小整数提升后再按表达式类型选择
int ce_generic_promote_a(int x, int k) {
    unsigned char v = (unsigned char)x;
    int type = SIGNATURE(+v);
    return type == 0 ? x : k;
}

int ce_generic_promote_b(int x, int k) {
    unsigned char v = (unsigned char)x;
    int type = SIGNATURE(+v);
    return type == 1 ? x : k;
}

// 条件表达式的共同类型决定泛型分支
int ce_generic_cond_a(int x, int k) {
    int type = SIGNATURE(k ? (unsigned)x : 0u);
    (void)k;
    return type == 1 ? x : k;
}

int ce_generic_cond_b(int x, int k) {
    int type = SIGNATURE(k ? (unsigned)x : 0u);
    (void)k;
    return type == 0 ? x : k;
}

// 数组对象地址与首元素指针地址类型不同
int ce_generic_array_a(int x, int k) {
    Row r = {x, k};
    int *p = r;
    (void)p;
    return IS_ARRAY_ADDRESS(p) ? x : k;
}

int ce_generic_array_b(int x, int k) {
    Row r = {x, k};
    int *p = r;
    (void)p;
    return IS_ARRAY_ADDRESS(r) ? x : k;
}

// 数组形参调整成指针后再取地址
int ce_generic_decay_a(int x, int k) {
    int a[] = {x, k};
    int flag = parameter_adjusted(a);
    return flag ? a[0] : a[1];
}

int ce_generic_decay_b(int x, int k) {
    int a[] = {x, k};
    int flag = parameter_adjusted(a);
    return flag ? a[1] : a[0];
}
