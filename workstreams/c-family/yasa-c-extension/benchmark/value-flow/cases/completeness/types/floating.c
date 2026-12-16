// 完整度->类型系统->可精确表示的浮点运算

#include <complex.h>

// 正浮点数向零取整
int truncate_float_a(int x, int k) {
    return (int)((float)x / 2.0f) + k;
}

int truncate_float_b(int x, int k) {
    return (int)((float)x / 4.0f) + k;
}

// 负浮点数向零取整
int truncate_negative_a(int x, int k) {
    return (int)(-0.25 * x) + k;
}

int truncate_negative_b(int x, int k) {
    return (int)(-0.5 * x) + k;
}

// 浮点与整数相加后进行比较
int mixed_precision_a(int x, int k) {
    double y = k + 0.25 * x;
    return y >= k + 1.0;
}

int mixed_precision_b(int x, int k) {
    double y = k + 0.25 * x;
    return y >= k + 0.5;
}

// 复数的实部与虚部分开读取
int complex_value_a(int x, int k) {
    double _Complex z = x + k * _Complex_I;
    return (int)creal(z);
}

int complex_value_b(int x, int k) {
    double _Complex z = x + k * _Complex_I;
    return (int)cimag(z);
}
