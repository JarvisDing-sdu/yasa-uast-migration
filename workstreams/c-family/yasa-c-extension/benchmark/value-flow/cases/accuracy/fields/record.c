// 准确度->字段区分->结构体成员

typedef struct {
    int left, right;
} Pair;

// 指定初始化与字段区分
int field_a(int x, int k) {
    Pair p = {.left = x, .right = k};
    return p.right;
}

int field_b(int x, int k) {
    Pair p = {.left = x, .right = k};
    return p.left;
}

// 复合字面量与箭头访问
int compound_a(int x, int k) {
    Pair *p = &(Pair){x, k};
    return p->right;
}

int compound_b(int x, int k) {
    Pair *p = &(Pair){x, k};
    return p->left;
}

// 经指针覆盖单个字段
int field_update_a(int x, int k) {
    Pair p = {x, x};
    Pair *q = &p;
    q->right = k;
    return p.left;
}

int field_update_b(int x, int k) {
    Pair p = {x, x};
    Pair *q = &p;
    q->right = k;
    return p.right;
}

// 省略的结构体字段隐式初始化
int record_zero_a(int x, int k) {
    Pair p = {.right = x + k};
    return p.left;
}

int record_zero_b(int x, int k) {
    Pair p = {.right = x + k};
    return p.right;
}
