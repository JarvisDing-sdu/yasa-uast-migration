// 准确度->求值与系统接口->分支中嵌套的选择标签

static inline int choose_scope(int tag, int first, int second) {
    int v = 0;
    switch (tag) {
    case 0: {
    case 1:
        v = first;
        break;
    }
    default:
        v = second;
    }
    return v;
}

static inline int choose_loop(int tag, int value, int mark) {
    int v = mark;
    switch (tag) {
    case 0:
        do {
            v += value; /* fall through */
        case 1:
            v += mark;
        } while (0);
    }
    return v;
}

static inline int inside_condition(int tag, int value, int mark) {
    int v = mark;
    switch (tag) {
    case 0:
        if (mark) {
        case 1:
            v = value;
            break;
        }
        break;
    }
    return v;
}

// 嵌套块内的标签和外层 default
int ce_nested_braces_a(int x, int k) {
    return choose_scope(k + 2, x, k);
}

int ce_nested_braces_b(int x, int k) {
    return choose_scope(k, x, k);
}

// 跳入 do 语句内部时忽略标签前的一次累加
int ce_nested_do_a(int x, int k) {
    return choose_loop(0, x, k);
}

int ce_nested_do_b(int x, int k) {
    return choose_loop(1, x, k);
}

// 直接跳到条件体内的标签会跳过条件求值
int ce_nested_if_a(int x, int k) {
    return inside_condition(0, x, 0) + k;
}

int ce_nested_if_b(int x, int k) {
    return inside_condition(1, x, 0) + k;
}

// 嵌套选择的结果被第二次选择覆盖
int ce_nested_mask_a(int x, int k) {
    return choose_scope(0, choose_scope(k, x, k), k);
}

int ce_nested_mask_b(int x, int k) {
    return choose_scope(2, choose_scope(k, x, k), k);
}
