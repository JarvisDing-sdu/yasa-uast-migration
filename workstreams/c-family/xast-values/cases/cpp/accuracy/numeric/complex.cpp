// 准确度->数值与标准库->复数和坐标投影

#include <complex>

namespace {
using Z = std::complex<double>;
}

// 复数实部与虚部分开读取
int cx_complex_parts_a(int x, int k) {
    Z z{double(x), double(k)};
    return int(z.imag());
}

int cx_complex_parts_b(int x, int k) {
    Z z{double(x), double(k)};
    return int(z.real());
}

// 共轭后实部与虚部符号
int cx_complex_conj_a(int x, int k) {
    auto z = std::conj(Z{double(k), double(x)});
    return int(z.real());
}

int cx_complex_conj_b(int x, int k) {
    auto z = std::conj(Z{double(k), double(x)});
    return int(z.imag());
}

// 复数乘虚数单位后分量交换
int cx_complex_rotate_a(int x, int k) {
    auto z = Z{double(x), double(k)} * Z{0, 1};
    return int(z.imag());
}

int cx_complex_rotate_b(int x, int k) {
    auto z = Z{double(x), double(k)} * Z{0, 1};
    return int(z.real());
}

// 模方与分量抵消
int cx_complex_norm_a(int x, int k) {
    Z z{double(x), double(k)};
    int n = int(std::norm(z));
    return n;
}

int cx_complex_norm_b(int x, int k) {
    Z z{double(x), double(k)};
    int n = int(std::norm(z));
    return n - x * x;
}
