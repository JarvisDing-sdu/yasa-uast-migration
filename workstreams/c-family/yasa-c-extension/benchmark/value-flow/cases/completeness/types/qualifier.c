// 完整度->类型系统->类型限定符

static inline int sum_restricted(int *restrict dst, const int *restrict src) {
    *dst = *src + 1;
    return *dst;
}

// 只读指针观察原对象更新
int const_view_a(int x, int k) {
    int a = k;
    const int *view = &a;
    int snapshot = *view;
    a = x;
    (void)snapshot;
    return snapshot;
}

int const_view_b(int x, int k) {
    int a = k;
    const int *view = &a;
    int snapshot = *view;
    a = x;
    (void)snapshot;
    return *view;
}

// 局部 volatile 对象的顺序读写
int volatile_view_a(int x, int k) {
    volatile int a = x;
    int before = a;
    a = k;
    (void)before;
    return before;
}

int volatile_view_b(int x, int k) {
    volatile int a = x;
    int before = a;
    a = k;
    (void)before;
    return a;
}

// restrict 形参接收互不重叠的对象
int restrict_objects_a(int x, int k) {
    int n = k;
    return sum_restricted(&n, &x);
}

int restrict_objects_b(int x, int k) {
    int n = x;
    return sum_restricted(&n, &k);
}

// 不可改指向的指针允许更新所指值
int const_pointer_a(int x, int k) {
    int a = k, b = k;
    int *const fixed = &b;
    *fixed = x;
    (void)a;
    return a;
}

int const_pointer_b(int x, int k) {
    int a = k, b = k;
    int *const fixed = &b;
    *fixed = x;
    (void)a;
    return b;
}
