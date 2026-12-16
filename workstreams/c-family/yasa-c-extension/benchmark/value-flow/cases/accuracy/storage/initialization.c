// 准确度->存储与作用域->初始化时机

typedef struct {
    int left, right;
} Pair;

// 循环内复合字面量每轮重新初始化
int literal_loop_a(int x, int k) {
    int v[2];
    for (int i = 0; i < 2; ++i) {
        Pair *p = &(Pair){i == 0 ? x : k, k};
        v[i] = p->left;
    }
    return v[1];
}

int literal_loop_b(int x, int k) {
    int v[2];
    for (int i = 0; i < 2; ++i) {
        Pair *p = &(Pair){i == 0 ? x : k, k};
        v[i] = p->left;
    }
    return v[0];
}

// 指定初始化后未指定位置按顺序推进
int designated_follow_a(int x, int k) {
    int v[5] = {[2] = k, x};
    return v[3];
}

int designated_follow_b(int x, int k) {
    int v[5] = {[2] = k, x};
    return v[4];
}

// 在内部对象生命周期结束前按值复制
int inner_lifetime_a(int x, int k) {
    Pair dst;
    {
        Pair inner = {x, k};
        dst = inner;
    }
    return dst.left;
}

int inner_lifetime_b(int x, int k) {
    Pair dst;
    {
        Pair inner = {x, k};
        dst = inner;
    }
    return dst.right;
}

// 嵌套指定成员和未初始化的对应字段
int nested_initializer_a(int x, int k) {
    struct Container {
        Pair v[2];
    } s = {.v[1].right = x, .v[0].left = k};

    return s.v[0].right;
}

int nested_initializer_b(int x, int k) {
    struct Container {
        Pair v[2];
    } s = {.v[1].right = x, .v[0].left = k};

    return s.v[1].right;
}
