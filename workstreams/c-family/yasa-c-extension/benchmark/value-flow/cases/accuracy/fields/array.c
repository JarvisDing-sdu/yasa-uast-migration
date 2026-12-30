// 准确度->字段区分->数组与下标

// 相邻数组元素
int array_a(int x, int k) {
    int a[3] = {0};
    a[k] = x;
    return a[k + 1];
}

int array_b(int x, int k) {
    int a[3] = {0};
    a[k] = x;
    return a[k];
}

// 指定下标和未显式赋值的空位
int sparse_init_a(int x, int k) {
    int v[5] = {[0] = k, [3] = x};
    return v[3];
}

int sparse_init_b(int x, int k) {
    int v[5] = {[0] = k, [3] = x};
    return v[2];
}

// 下标表的两次索引
int permutation_a(int x, int k) {
    int order[] = {2, 0, 1};
    int v[] = {k, x, k};
    return v[order[k]];
}

int permutation_b(int x, int k) {
    int order[] = {2, 0, 1};
    int v[] = {k, x, k};
    return v[order[2 - k]];
}

// 顺序初始化中的尾部补零
int zero_tail_a(int x, int k) {
    int v[4] = {k, x};
    return v[1];
}

int zero_tail_b(int x, int k) {
    int v[4] = {k, x};
    return v[3];
}
