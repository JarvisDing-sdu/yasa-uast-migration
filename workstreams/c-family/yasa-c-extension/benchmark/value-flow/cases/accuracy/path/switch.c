// 准确度->路径敏感->多路分支

// switch 在有限输入域中的可达性
int choice_a(int x, int k) {
    switch (k) {
    case 0:
        return x;
    default:
        return k;
    }
}

int choice_b(int x, int k) {
    switch (k) {
    case 2:
        return x;
    default:
        return k;
    }
}

// switch 穿透与显式 break
int fallthrough_a(int x, int k) {
    int y = k;
    switch (k) {
    case 0:
        y = x;
        break;
    default:
        y = 1;
    }
    return y;
}

int fallthrough_b(int x, int k) {
    int y = k;
    switch (k) {
    case 0:
        y = x; /* fall through */
    default:
        y = 1;
    }
    return y;
}

// 共享 case 标签和不可达 default
int case_group_a(int x, int k) {
    switch (k) {
    case 0:
    case 1:
        return 7;
    default:
        return x;
    }
}

int case_group_b(int x, int k) {
    switch (k) {
    case 0:
    case 1:
        return x;
    default:
        return 7;
    }
}

// switch 中 break 只退出内层分支
int switch_in_loop_a(int x, int k) {
    int a = k, b = k;
    for (int i = 0; i < 2; ++i) {
        switch (i) {
        case 0:
            a = x;
            break;
        default:
            b = k;
        }
    }
    (void)a;
    (void)b;
    return a;
}

int switch_in_loop_b(int x, int k) {
    int a = k, b = k;
    for (int i = 0; i < 2; ++i) {
        switch (i) {
        case 0:
            a = x;
            break;
        default:
            b = k;
        }
    }
    (void)a;
    (void)b;
    return b;
}
