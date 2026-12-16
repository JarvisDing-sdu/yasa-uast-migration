// 准确度->顺序敏感->迭代和终止

// while 累积与终止游标区分
int while_cursor_a(int x, int k) {
    int v[] = {x, k};
    int i = 0, sum = 0;
    while (i < 2)
        sum += v[i++];
    (void)sum;
    return sum;
}

int while_cursor_b(int x, int k) {
    int v[] = {x, k};
    int i = 0, sum = 0;
    while (i < 2)
        sum += v[i++];
    (void)sum;
    return i;
}

// 哨兵限制可访问的前缀
int sentinel_a(int x, int k) {
    int v[] = {k, -1, x, -1};
    int i = 0;
    while (v[i] >= 0)
        ++i;
    return v[i - 1];
}

int sentinel_b(int x, int k) {
    int v[] = {k, -1, x, -1};
    int i = 0;
    while (v[i] >= 0)
        ++i;
    return v[i + 1];
}

// 最后一次迭代覆盖较早写入
int last_write_a(int x, int k) {
    int a = 0, b = 0;
    for (int i = 0; i < 2; ++i) {
        a = i ? x : k;
        b = i ? k : x;
    }
    (void)a;
    (void)b;
    return a;
}

int last_write_b(int x, int k) {
    int a = 0, b = 0;
    for (int i = 0; i < 2; ++i) {
        a = i ? x : k;
        b = i ? k : x;
    }
    (void)a;
    (void)b;
    return b;
}

// 输入只控制重复次数
int trip_count_a(int x, int k) {
    int i = 0, total = k;
    while (i < x) {
        total += 2;
        ++i;
    }
    (void)total;
    return i == x;
}

int trip_count_b(int x, int k) {
    int i = 0, total = k;
    while (i < x) {
        total += 2;
        ++i;
    }
    (void)total;
    return total;
}
