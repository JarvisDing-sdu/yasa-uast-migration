// 准确度->顺序敏感->读取时机

// 无条件和条件覆盖
int overwrite_a(int x, int k) {
    int y = x;
    y = k;
    return y;
}

int overwrite_b(int x, int k) {
    int y = x;
    if (k)
        y = k;
    return y;
}

// 覆盖前快照与覆盖后的对象
int snapshot_a(int x, int k) {
    int a = x;
    int saved = a;
    a = k;
    (void)saved;
    return saved;
}

int snapshot_b(int x, int k) {
    int a = x;
    int saved = a;
    a = k;
    (void)saved;
    return a;
}

// 经临时变量交换两个值
int swap_a(int x, int k) {
    int a = x, b = k;
    int t = a;
    a = b;
    b = t;
    return a;
}

int swap_b(int x, int k) {
    int a = x, b = k;
    int t = a;
    a = b;
    b = t;
    return b;
}

// 逗号运算符保证左侧先求值
int sequenced_a(int x, int k) {
    int y = k;
    return (y = x, y);
}

int sequenced_b(int x, int k) {
    int y = x;
    return (y = k, y);
}
