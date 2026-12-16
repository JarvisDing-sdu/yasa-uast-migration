// 完整度->预处理->宏作用范围

#define VF_OP(a, b) ((a) + (b))
#define VF_SAVED(a, b) VF_OP(a, b)

static inline int before_change(int a, int b) {
    return VF_SAVED(a, b);
}

#undef VF_OP
#define VF_OP(a, b) (b)
#define VF_BLOCK(slot, v)                                                                      \
    do {                                                                                       \
        int vf_temp = (v);                                                                     \
        (slot) = vf_temp;                                                                      \
    } while (0)
#define VF_INIT(a, b) {.n = (a), .other = (b)}
#define VF_STEPS(Y) Y(0) Y(1)

// 宏重定义之前和之后的展开位置
int undef_a(int x, int k) {
    return before_change(x, k);
}

int undef_b(int x, int k) {
    (void)x;
    return VF_SAVED(x, k);
}

// 语句宏的临时变量具有独立块作用域
int stmt_macro_a(int x, int k) {
    int vf_temp = k, y = k;
    VF_BLOCK(y, x);
    (void)vf_temp;
    (void)y;
    return vf_temp;
}

int stmt_macro_b(int x, int k) {
    int vf_temp = k, y = k;
    VF_BLOCK(y, x);
    (void)vf_temp;
    (void)y;
    return y;
}

// 宏生成指定初始化器
int designated_macro_a(int x, int k) {
    struct Item {
        int other, n;
    } obj = VF_INIT(x, k);

    return obj.other;
}

int designated_macro_b(int x, int k) {
    struct Item {
        int other, n;
    } obj = VF_INIT(x, k);

    return obj.n;
}

// 列表宏生成两次数组赋值
int x_macro_a(int x, int k) {
    int a[2] = {k, k};
#define VF_SET(i) a[i] = (i == k ? x : k);
    VF_STEPS(VF_SET)
#undef VF_SET
    return a[k];
}

int x_macro_b(int x, int k) {
    int a[2] = {k, k};
#define VF_SET(i) a[i] = (i == k ? x : k);
    VF_STEPS(VF_SET)
#undef VF_SET
    return a[1 - k];
}
