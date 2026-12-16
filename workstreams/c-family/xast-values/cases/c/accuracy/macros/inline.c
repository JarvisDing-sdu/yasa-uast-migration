// 准确度->预处理与类型选择->内联包装与作用域

typedef struct {
    int x, k;
} Entry;

static inline int get_x(const Entry *e) {
    return e->x;
}

static inline int get_k(const Entry *e) {
    return e->k;
}

#define LOAD(obj, key) get_##key(&(obj))
#define VALUES_OF(e) (e).x, (e).k
#define ASSIGN_PAIR(a, b, target)                                                              \
    do {                                                                                       \
        Entry t = {(a), (b)};                                                                  \
        *(target) = t;                                                                         \
    } while (0)

static inline int read_pair(int a, int b, int flag) {
    return flag ? a : b;
}

// 宏选择内联函数并传递结构地址
int ce_inline_field_a(int x, int k) {
    Entry a = {x, k};
    return LOAD(a, k);
}

int ce_inline_field_b(int x, int k) {
    Entry a = {x, k};
    return LOAD(a, x);
}

// 单个宏展开成多个函数实参
int ce_inline_multi_a(int x, int k) {
    Entry a = {x, k};
    return read_pair(VALUES_OF(a), 0);
}

int ce_inline_multi_b(int x, int k) {
    Entry a = {x, k};
    return read_pair(VALUES_OF(a), 1);
}

// 宏内局部对象整体写回后再读取
int ce_inline_store_a(int x, int k) {
    Entry a = {0};
    ASSIGN_PAIR(x, k, &a);
    return get_x(&a);
}

int ce_inline_store_b(int x, int k) {
    Entry a = {0};
    ASSIGN_PAIR(x, k, &a);
    return get_k(&a);
}

// 宏体局部变量遮蔽同名外部变量
int ce_inline_shadow_a(int x, int k) {
    Entry t = {k, k};
    Entry dest = {0};
    ASSIGN_PAIR(x, k, &dest);
    (void)t;
    (void)dest;
    return get_x(&t);
}

int ce_inline_shadow_b(int x, int k) {
    Entry t = {k, k};
    Entry dest = {0};
    ASSIGN_PAIR(x, k, &dest);
    (void)t;
    (void)dest;
    return get_x(&dest);
}
