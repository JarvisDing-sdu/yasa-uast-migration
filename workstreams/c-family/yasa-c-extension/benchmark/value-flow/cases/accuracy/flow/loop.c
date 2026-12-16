// 准确度->顺序敏感->循环携带依赖

// 循环能否执行零次
int loop_a(int x, int k) {
    int y = x;
    for (int i = 0; i <= k; ++i)
        y = i;
    return y;
}

int loop_b(int x, int k) {
    int y = x;
    for (int i = 0; i < k; ++i)
        y = i;
    return y;
}

// do-while 先执行一次再判断条件
int do_once_a(int x, int k) {
    int y = k;
    do {
        y = x;
    } while (0);
    return y;
}

int do_once_b(int x, int k) {
    int y = x;
    do {
        y = k;
    } while (0);
    return y;
}

// 循环移位后值所在的位置
int shift_register_a(int x, int k) {
    int v[] = {x, k, k};
    for (int i = 2; i > 0; --i)
        v[i] = v[i - 1];
    return v[2];
}

int shift_register_b(int x, int k) {
    int v[] = {x, k, k};
    for (int i = 2; i > 0; --i)
        v[i] = v[i - 1];
    return v[1];
}

// 内外两层循环分开累积
int nested_loop_a(int x, int k) {
    int a[2] = {0};
    for (int i = 0; i < 2; ++i)
        for (int j = 0; j <= k; ++j)
            a[i] += (i == k) ? x : j;
    return a[k];
}

int nested_loop_b(int x, int k) {
    int a[2] = {0};
    for (int i = 0; i < 2; ++i)
        for (int j = 0; j <= k; ++j)
            a[i] += (i == k) ? x : j;
    return a[1 - k];
}
