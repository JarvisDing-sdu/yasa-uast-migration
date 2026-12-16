// 完整度->求值与系统接口->后向跳转和标签边界

static inline int accumulate(int n, int value) {
    int sum = 0;
again:
    if (n <= 0)
        goto done;
    sum += value;
    --n;
    goto again;
done:
    return sum;
}

// 后向 goto 执行固定或零次累加
int ce_labels_back_a(int x, int k) {
    return accumulate(0, x) + k;
}

int ce_labels_back_b(int x, int k) {
    return accumulate(k + 1, x);
}

// 跨层退出在不同位置保留最近一次写入
int ce_labels_block_a(int x, int k) {
    int a = k;
    for (int i = 0; i < 2; ++i) {
        for (int j = 0; j < 2; ++j) {
            a = x;
            if (j == k)
                goto out;
        }
    }
out:
    a = k;
    return a;
}

int ce_labels_block_b(int x, int k) {
    int a = k;
    for (int i = 0; i < 2; ++i) {
        for (int j = 0; j < 2; ++j) {
            a = x;
            if (j == k)
                goto out;
        }
    }
    a = k;
out:
    return a;
}

// 标签指向复合语句并就地声明局部量
int ce_labels_jump_a(int x, int k) {
    (void)x;
    int a = k;
    if (k)
        goto chosen;
    return a;
    chosen: {
        int n = k;
        return n;
    }
}

int ce_labels_jump_b(int x, int k) {
    int a = k;
    if (k)
        goto chosen;
    return a;
    chosen: {
        int n = x;
        return n;
    }
}

// 从显式跳转进入 switch 内部普通标签
int ce_labels_case_a(int x, int k) {
    int v = k;
    if (k)
        goto apply;
    switch (k) {
    case 0:
        break;
    apply:
        v = x;
        break;
    default:
        v = k;
    }
    return v;
}

int ce_labels_case_b(int x, int k) {
    int v = k;
    if (k)
        goto apply;
    switch (k) {
    case 0:
        break;
    apply:
        v = x;
        v = k;
        break;
    default:
        v = k;
    }
    return v;
}
