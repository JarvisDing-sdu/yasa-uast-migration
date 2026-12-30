// 准确度->路径敏感->有限域约束

// 两个区间交集是否为空
int interval_a(int x, int k) {
    return k * k < 1 && k > 0 ? x : 0;
}

int interval_b(int x, int k) {
    return k * k <= 1 && k > 0 ? x : 0;
}

// 互补下标与等式约束
int complement_a(int x, int k) {
    int j = 1 - k;
    return j != k ? x : 0;
}

int complement_b(int x, int k) {
    int j = 1 - k;
    return j == k ? x : 0;
}

// 奇偶条件与倍数约束
int congruence_a(int x, int k) {
    int t = 2 * k + 1;
    return t % 2 == 0 ? x : k;
}

int congruence_b(int x, int k) {
    int t = 2 * k + 1;
    return t % 2 == 1 ? x : k;
}

// 乘积为零的可行条件
int path_product_a(int x, int k) {
    int q = k * (1 - k);
    return q == 0 ? x : k;
}

int path_product_b(int x, int k) {
    int q = k * (1 - k);
    return q != 0 ? x : k;
}
