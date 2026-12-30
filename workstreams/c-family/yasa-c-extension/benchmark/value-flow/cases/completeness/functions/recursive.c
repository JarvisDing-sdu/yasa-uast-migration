// 完整度->函数机制->有界递归

static inline int step(int x, int n) {
    return n ? step(x, n - 1) : x;
}

static inline int fold(const int *v, int n) {
    return n ? v[0] + fold(v + 1, n - 1) : 0;
}

static inline int right_turn(int a, int b, int n);

static inline int left_turn(int a, int b, int n) {
    return n ? right_turn(a, b, n - 1) : a;
}

static inline int right_turn(int a, int b, int n) {
    return n ? left_turn(a, b, n - 1) : b;
}

static inline void store_at(int *v, int n, int x) {
    if (n)
        store_at(v + 1, n - 1, x);
    else
        *v = x;
}

// 递归深度与返回值
int recursion_a(int x, int k) {
    return step(x, k + 1);
}

int recursion_b(int x, int k) {
    return step(k, x + 1);
}

// 递归求和落在不同长度的前缀中
int recursive_array_a(int x, int k) {
    int a[] = {k, x};
    return fold(a, 1);
}

int recursive_array_b(int x, int k) {
    int a[] = {k, x};
    return fold(a, 2);
}

// 互递归奇偶深度对应不同返回值
int mutual_a(int x, int k) {
    return left_turn(x, k, 2);
}

int mutual_b(int x, int k) {
    return left_turn(x, k, 3);
}

// 递归传递递增指针到终止层
int recursive_out_a(int x, int k) {
    int v[2] = {0};
    store_at(v, k, x);
    return v[1 - k];
}

int recursive_out_b(int x, int k) {
    int v[2] = {0};
    store_at(v, k, x);
    return v[k];
}
