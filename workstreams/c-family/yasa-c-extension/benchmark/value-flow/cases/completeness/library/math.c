// 完整度->标准库->浮点分解和重组

#include <math.h>

// modf 的整数输出与小数返回值
int split_fraction_a(int x, int k) {
    double integral;
    double fraction = modf(x + 0.5 * k, &integral);
    (void)fraction;
    return (int)integral;
}

int split_fraction_b(int x, int k) {
    double integral;
    double fraction = modf(x + 0.5 * k, &integral);
    (void)fraction;
    return (int)(fraction * 2);
}

// frexp 对二的幂返回固定尾数和不同指数
int decompose_a(int x, int k) {
    int exponent;
    double m = frexp((double)(1 << x), &exponent);
    (void)m;
    return (int)(m * 2) + k;
}

int decompose_b(int x, int k) {
    int exponent;
    double m = frexp((double)(1 << x), &exponent);
    (void)m;
    return exponent + k;
}

// ldexp 按二进制指数恢复量级
int binary_exponent_a(int x, int k) {
    return (int)ldexp(1.0, x) + k;
}

int binary_exponent_b(int x, int k) {
    return (int)ldexp(0.0, x) + k;
}

// copysign 只复制符号不复制绝对值
int sign_transfer_a(int x, int k) {
    return (int)copysign(1.0, x + 1.0) + k;
}

int sign_transfer_b(int x, int k) {
    return (int)copysign(x, k + 1.0);
}
