// 准确度->对象区分->容器内别名

typedef struct {
    int *ptr;
    int payload;
} Cell;

typedef struct {
    Cell c[2];
} Tray;

// 嵌套对象中两个字段共享相同地址
int nested_alias_a(int x, int k) {
    int n = k;
    Tray t = {{{&n, k}, {&n, k}}};
    *t.c[0].ptr = x;
    return *t.c[1].ptr;
}

int nested_alias_b(int x, int k) {
    int n = k;
    Tray t = {{{&n, k}, {&n, k}}};
    *t.c[0].ptr = x;
    return t.c[1].payload;
}

// 复制容器后单独重绑定内部指针
int relink_a(int x, int k) {
    int a = x, b = k;
    Cell c = {&a, k}, d = c;
    d.ptr = &b;
    (void)d;
    return *d.ptr;
}

int relink_b(int x, int k) {
    int a = x, b = k;
    Cell c = {&a, k}, d = c;
    d.ptr = &b;
    (void)d;
    return *c.ptr;
}

// 指针字段指向同一结构体中的成员
int self_member_a(int x, int k) {
    Cell c = {0, k};
    c.ptr = &c.payload;
    Cell saved = c;
    *saved.ptr = x;
    return saved.payload;
}

int self_member_b(int x, int k) {
    Cell c = {0, k};
    c.ptr = &c.payload;
    Cell saved = c;
    *saved.ptr = x;
    return c.payload;
}

// 二维指针表中多条路径指向同一值
int ptr_matrix_a(int x, int k) {
    int a = k, b = k;
    int *t[2][2] = {{&a, &b}, {&b, &a}};
    *t[0][k] = x;
    return *t[1][1 - k];
}

int ptr_matrix_b(int x, int k) {
    int a = k, b = k;
    int *t[2][2] = {{&a, &b}, {&b, &a}};
    *t[0][k] = x;
    return *t[1][k];
}
