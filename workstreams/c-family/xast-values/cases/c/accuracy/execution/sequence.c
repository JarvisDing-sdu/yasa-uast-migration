// 准确度->求值与系统接口->顺序点和短路求值

static inline int assign_return(int *p, int n) {
    *p = n;
    return n;
}

// 逗号操作符隔开同一对象的读写
int ce_sequence_comma_a(int x, int k) {
    int v = k;
    int previous = (v = x, v);
    v = k;
    (void)previous;
    return previous;
}

int ce_sequence_comma_b(int x, int k) {
    int v = k;
    int previous = (v = x, v);
    v = k;
    (void)previous;
    return v;
}

// 逻辑与右侧函数的条件性副作用
int ce_sequence_and_a(int x, int k) {
    int a = k, b = k;
    (void)(k && assign_return(&a, x));
    (void)(k && assign_return(&b, k));
    return b;
}

int ce_sequence_and_b(int x, int k) {
    int a = k, b = k;
    (void)(k && assign_return(&a, x));
    (void)(k && assign_return(&b, k));
    return a;
}

// 逻辑或右操作数只在左边为零时执行
int ce_sequence_or_a(int x, int k) {
    int a = k, b = k;
    (void)(k || assign_return(&a, x));
    (void)(!k || assign_return(&b, k));
    return a;
}

int ce_sequence_or_b(int x, int k) {
    int a = k, b = k;
    (void)(k || assign_return(&a, x));
    (void)(!k || assign_return(&b, k));
    return b;
}

// 条件运算按选中分支更新不同目标
int ce_sequence_cond_a(int x, int k) {
    int a = k, b = k;
    (void)(k ? assign_return(&a, x) : assign_return(&b, k));
    return a;
}

int ce_sequence_cond_b(int x, int k) {
    int a = k, b = k;
    (void)(k ? assign_return(&a, x) : assign_return(&b, k));
    return b;
}
