// 完整度->数值与标准库->整数算法与边界钳制

#include <algorithm>
#include <numeric>
#include <utility>

// clamp 非退化和退化区间
int cx_math_clamp_a(int x, int k) {
    [[maybe_unused]] int hi = k + 1;
    return std::clamp(x, 0, hi);
}

int cx_math_clamp_b(int x, int k) {
    [[maybe_unused]] int hi = k + 1;
    return std::clamp(x, k, k);
}

// midpoint 的舍入方向与对称端点
int cx_math_midpoint_a(int x, int k) {
    return std::midpoint(x, 4) + k;
}

int cx_math_midpoint_b(int x, int k) {
    return std::midpoint(x, 6 - x) + k;
}

// 整型公约数运算和恒等约束
int cx_math_gcd_a(int x, int k) {
    return std::gcd(x, 1) + k;
}

int cx_math_gcd_b(int x, int k) {
    return std::gcd(x, 6) + k;
}

// 有序限制下 minmax 的两个结果
int cx_math_minmax_a(int x, int k) {
    int fixed = k + 4;
    auto bounds = std::minmax(x, fixed);
    return bounds.second;
}

int cx_math_minmax_b(int x, int k) {
    int fixed = k + 4;
    auto bounds = std::minmax(x, fixed);
    return bounds.first;
}
