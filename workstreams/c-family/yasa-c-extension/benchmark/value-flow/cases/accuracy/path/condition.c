// 准确度->路径敏感->关联条件

// 前后分支条件相关
int branch_a(int x, int k) {
    int y = k ? x : 0;
    return k ? y : 0;
}

int branch_b(int x, int k) {
    int y = k ? x : 0;
    return k ? 0 : y;
}

// 提前返回限制后续可达路径
int early_return_a(int x, int k) {
    if (k)
        return 0;
    if (k)
        return x;
    return 1;
}

int early_return_b(int x, int k) {
    if (k)
        return 0;
    if (!k)
        return x;
    return 1;
}

// 逻辑与短路决定是否执行赋值
int short_and_a(int x, int k) {
    int y = k;
    int taken = k && ((y = x) >= 0);
    (void)taken;
    return k ? y : 0;
}

int short_and_b(int x, int k) {
    int y = k;
    int taken = k && ((y = x) >= 0);
    (void)taken;
    return k ? 0 : y;
}

// 逻辑或短路决定右侧副作用
int short_or_a(int x, int k) {
    int y = k;
    int taken = k || ((y = x) >= 0);
    (void)taken;
    return k ? y : 0;
}

int short_or_b(int x, int k) {
    int y = k;
    int taken = k || ((y = x) >= 0);
    (void)taken;
    return k ? 0 : y;
}
