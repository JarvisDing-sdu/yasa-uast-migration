// 完整度->数值与标准库->序列变换和前缀计算

#include <numeric>
#include <functional>

// partial_sum 计算前缀和
int cx_scan_partial_a(int x, int k) {
    int a[] = {k, x, 1};
    int out[3] = {};
    std::partial_sum(a, a + 3, out);
    return out[2];
}

int cx_scan_partial_b(int x, int k) {
    int a[] = {k, x, 1};
    int out[3] = {};
    std::partial_sum(a, a + 3, out);
    return out[0];
}

// exclusive_scan 输出不包含当前位置
int cx_scan_exclusive_a(int x, int k) {
    int a[] = {k, x, 1};
    int out[3] = {};
    std::exclusive_scan(a, a + 3, out, 0);
    return out[1];
}

int cx_scan_exclusive_b(int x, int k) {
    int a[] = {k, x, 1};
    int out[3] = {};
    std::exclusive_scan(a, a + 3, out, 0);
    return out[2];
}

// 相邻差分中前一位置被抵消
int cx_scan_diff_a(int x, int k) {
    int a[] = {x, x + k};
    int out[2] = {};
    std::adjacent_difference(a, a + 2, out);
    return out[1];
}

int cx_scan_diff_b(int x, int k) {
    int a[] = {x, x + k};
    int out[2] = {};
    std::adjacent_difference(a, a + 2, out);
    return out[0];
}

// 内积的零权重与非零权重
int cx_scan_dot_a(int x, int k) {
    [[maybe_unused]] int a[] = {x, k}, u[] = {1, 0}, v[] = {0, 1};
    return std::inner_product(a, a + 2, u, 0);
}

int cx_scan_dot_b(int x, int k) {
    [[maybe_unused]] int a[] = {x, k}, u[] = {1, 0}, v[] = {0, 1};
    return std::inner_product(a, a + 2, v, 0);
}
