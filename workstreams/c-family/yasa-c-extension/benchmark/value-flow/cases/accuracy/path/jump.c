// 准确度->路径敏感->显式跳转

// goto 汇合后的覆盖
int jump_a(int x, int k) {
    int y = x;
    if (k)
        goto done;
    y = 0;
done:
    return y;
}

int jump_b(int x, int k) {
    int y = x;
    if (k)
        goto done;
    y = 0;
done:
    y = k;
    return y;
}

// break 与赋值的先后顺序
int break_order_a(int x, int k) {
    int y = k;
    for (int i = 0; i < 2; ++i) {
        if (i == 0)
            break;
        y = x;
    }
    return y;
}

int break_order_b(int x, int k) {
    int y = k;
    for (int i = 0; i < 2; ++i) {
        y = x;
        if (i == 0)
            break;
    }
    return y;
}

// continue 跳过一个循环槽位
int continue_slot_a(int x, int k) {
    int v[2] = {0};
    for (int i = 0; i < 2; ++i) {
        if (i == k)
            continue;
        v[i] = x;
    }
    return v[1 - k];
}

int continue_slot_b(int x, int k) {
    int v[2] = {0};
    for (int i = 0; i < 2; ++i) {
        if (i == k)
            continue;
        v[i] = x;
    }
    return v[k];
}

// 有界反向 goto 与循环末次写入
int back_edge_a(int x, int k) {
    int i = 0, y = k, z = k;
again:
    z = y;
    y = i ? k : x;
    if (++i < 2)
        goto again;
    (void)z;
    return y;
}

int back_edge_b(int x, int k) {
    int i = 0, y = k, z = k;
again:
    z = y;
    y = i ? k : x;
    if (++i < 2)
        goto again;
    (void)z;
    return z;
}
