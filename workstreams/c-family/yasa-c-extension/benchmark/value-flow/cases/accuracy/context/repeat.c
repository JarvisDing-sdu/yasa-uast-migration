// 准确度->调用上下文->多个调用点

typedef struct {
    int n;
} Number;

static inline int plus_one(int n) {
    return n + 1;
}

static inline void add_to(int *p, int n) {
    *p += n;
}

static inline Number create(int n) {
    return (Number){n};
}

static inline int read_num(const Number *p) {
    return p->n;
}

// 同一函数在两个调用点分别求值
int two_calls_a(int x, int k) {
    int a = plus_one(x);
    int b = plus_one(k);
    (void)a;
    return b;
}

int two_calls_b(int x, int k) {
    int a = plus_one(x);
    int b = plus_one(k);
    (void)b;
    return a;
}

// 相同写回过程作用于不同对象
int context_out_a(int x, int k) {
    int a = 0, b = 0;
    add_to(&a, x);
    add_to(&b, k);
    return a;
}

int context_out_b(int x, int k) {
    int a = 0, b = 0;
    add_to(&a, x);
    add_to(&b, k);
    return b;
}

// 工厂函数的不同返回对象
int by_value_a(int x, int k) {
    Number a = create(k), b = create(x);
    (void)a;
    (void)b;
    return a.n;
}

int by_value_b(int x, int k) {
    Number a = create(k), b = create(x);
    (void)a;
    (void)b;
    return b.n;
}

// 同一读取操作绑定不同接收对象
int bound_receiver_a(int x, int k) {
    Number v[2] = {{k}, {x}};
    int left = read_num(&v[0]), right = read_num(&v[1]);
    (void)left;
    (void)right;
    return right;
}

int bound_receiver_b(int x, int k) {
    Number v[2] = {{k}, {x}};
    int left = read_num(&v[0]), right = read_num(&v[1]);
    (void)left;
    (void)right;
    return left;
}
