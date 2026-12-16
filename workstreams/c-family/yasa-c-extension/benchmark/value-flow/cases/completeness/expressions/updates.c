// 完整度->表达式->赋值与副作用

// 后置自增的结果与更新后值
int postfix_a(int x, int k) {
    int y = x;
    int z = y++;
    (void)z;
    return (z == 0) + k;
}

int postfix_b(int x, int k) {
    int y = x;
    int z = y++;
    (void)z;
    return (y == 0) + k;
}

// 链式赋值完成后局部覆盖
int assign_chain_a(int x, int k) {
    int a, b;
    a = b = x;
    a = k;
    (void)a;
    (void)b;
    return a;
}

int assign_chain_b(int x, int k) {
    int a, b;
    a = b = x;
    a = k;
    (void)a;
    (void)b;
    return b;
}

// 复合赋值累加或覆盖原信息
int compound_assign_a(int x, int k) {
    int n = x;
    n += k;
    return n;
}

int compound_assign_b(int x, int k) {
    int n = x;
    n *= 0;
    return n + k;
}

// 后置自增前后的指针解引用
int prefix_ptr_a(int x, int k) {
    int v[2] = {k, x};
    int *p = v;
    int first = *p++;
    (void)first;
    return first;
}

int prefix_ptr_b(int x, int k) {
    int v[2] = {k, x};
    int *p = v;
    int first = *p++;
    (void)first;
    return *p;
}
