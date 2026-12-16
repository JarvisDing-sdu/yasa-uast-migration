// 完整度->表达式->关系与逻辑运算

// 逻辑非反映输入是否等于选择器
int negation_a(int x, int k) {
    return !(x - k);
}

int negation_b(int x, int k) {
    return !(x + k + 1);
}

// 逻辑与的两个谓词取交集
int predicate_and_a(int x, int k) {
    return (x == k) && (x > 1);
}

int predicate_and_b(int x, int k) {
    return (x == k) && (x < 2);
}

// 逻辑或的覆盖范围
int predicate_or_a(int x, int k) {
    return x < k || x > k;
}

int predicate_or_b(int x, int k) {
    return x <= k || x > k;
}

// 有符号偏移量与边界比较
int ordered_a(int x, int k) {
    return x - k < -1;
}

int ordered_b(int x, int k) {
    return x - k < 0;
}
