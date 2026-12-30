// 准确度->调用上下文->形参和输出参数

static inline void put(int *out, int value) {
    *out = value;
}

static inline void redirect_local(int *p, int *q, int value) {
    p = q;
    *p = value;
}

static inline void replace_slot(int **p, int *q) {
    *p = q;
}

static inline void pair_out(int *p, int *q, int a, int b) {
    *p = a;
    *q = b;
}

// 输出参数写回
int output_a(int x, int k) {
    int a = k, b = k;
    put(&b, x);
    return a;
}

int output_b(int x, int k) {
    int a = k;
    put(&a, x);
    return a;
}

// 修改指针形参只改变本次调用的副本
int local_ptr_a(int x, int k) {
    int a = k, b = k;
    redirect_local(&a, &b, x);
    return b;
}

int local_ptr_b(int x, int k) {
    int a = k, b = k;
    redirect_local(&a, &b, x);
    return a;
}

// 通过传入地址改写调用方指针
int ptr_out_a(int x, int k) {
    int a = k, b = x;
    int *p = &a;
    replace_slot(&p, &b);
    return a;
}

int ptr_out_b(int x, int k) {
    int a = k, b = x;
    int *p = &a;
    replace_slot(&p, &b);
    return *p;
}

// 两个输出地址相同导致后写覆盖
int overlap_out_a(int x, int k) {
    int a = 0, b = 0;
    pair_out(&a, &b, x, k);
    return a;
}

int overlap_out_b(int x, int k) {
    int a = 0;
    pair_out(&a, &a, x, k);
    return a;
}
