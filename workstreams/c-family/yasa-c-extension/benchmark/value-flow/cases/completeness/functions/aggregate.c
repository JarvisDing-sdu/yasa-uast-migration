// 完整度->函数机制->聚合类型传参

typedef struct {
    int left, right;
} Pair;

static inline Pair rotate(Pair p) {
    return (Pair){p.right, p.left};
}

static inline int change(Pair p, int n) {
    p.left = n;
    return p.left;
}

static inline Pair *select_pair(Pair *v, int i) {
    return v + i;
}

static inline int dot2(const int v[static 2], int a, int b) {
    return v[0] * a + v[1] * b;
}

// 返回整个结构体后取字段
int rotate_a(int x, int k) {
    Pair v = {k, x};
    return rotate(v).left;
}

int rotate_b(int x, int k) {
    Pair v = {k, x};
    return rotate(v).right;
}

// 值形参变更不修改调用者
int parameter_copy_a(int x, int k) {
    Pair p = {k, k};
    int n = change(p, x);
    (void)n;
    return p.left;
}

int parameter_copy_b(int x, int k) {
    Pair p = {k, k};
    int n = change(p, x);
    (void)n;
    return n;
}

// 返回调用者数组内元素的地址
int ptr_return_a(int x, int k) {
    Pair v[2] = {{x, k}, {k, x}};
    return select_pair(v, 1)->left;
}

int ptr_return_b(int x, int k) {
    Pair v[2] = {{x, k}, {k, x}};
    return select_pair(v, 0)->left;
}

// 带最小长度约定的数组形参
int array_parameter_a(int x, int k) {
    int v[] = {k, x};
    return dot2(v, 0, 1);
}

int array_parameter_b(int x, int k) {
    int v[] = {k, x};
    return dot2(v, 1, 0);
}
