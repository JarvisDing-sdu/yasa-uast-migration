// 完整度->表达式->条件表达式

// 三目表达式在域内可选分支
int ternary_a(int x, int k) {
    return k > 1 ? x : k;
}

int ternary_b(int x, int k) {
    return k == 1 ? x : k;
}

// 返回值仅由布尔控制条件决定
int conditional_value_a(int x, int k) {
    return x == k ? 2 : 3;
}

int conditional_value_b(int x, int k) {
    return x == k ? 2 : 2;
}

// 仅选中分支更新变量
int lazy_conditional_a(int x, int k) {
    int a = k, b = k;
    (void)(k ? (a = x) : (b = x));
    return k ? a : b;
}

int lazy_conditional_b(int x, int k) {
    int a = k, b = k;
    (void)(k ? (a = x) : (b = x));
    return k ? b : a;
}

// 嵌套三目中的相关条件
int nested_conditional_a(int x, int k) {
    int p = k == 0;
    return p ? (k ? x : 0) : 1;
}

int nested_conditional_b(int x, int k) {
    int p = k == 0;
    return p ? (k ? 0 : x) : 1;
}
