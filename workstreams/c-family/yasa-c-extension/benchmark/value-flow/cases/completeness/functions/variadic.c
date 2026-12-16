// 完整度->函数机制->可变参数

#include <stdarg.h>

static inline int nth(int i, ...) {
    va_list ap;
    va_start(ap, i);
    int value = 0;
    for (int j = 0; j <= i; ++j)
        value = va_arg(ap, int);
    va_end(ap);
    return value;
}

static inline int look_back(int i, ...) {
    va_list ap, saved;
    va_start(ap, i);
    va_copy(saved, ap);
    (void)va_arg(ap, int);
    int next = va_arg(ap, int);
    int first = va_arg(saved, int);
    va_end(saved);
    va_end(ap);
    return i ? next : first;
}

static inline int read_double(int take, ...) {
    va_list ap;
    va_start(ap, take);
    double first = va_arg(ap, double);
    int second = va_arg(ap, int);
    va_end(ap);
    return take ? (int)first : second;
}

// 读取指定位置的变参
int vararg_a(int x, int k) {
    return nth(1, k, x, k);
}

int vararg_b(int x, int k) {
    return nth(2, k, x, k);
}

// 复制参数游标后分别读取
int vararg_copy_a(int x, int k) {
    return look_back(1, x, k);
}

int vararg_copy_b(int x, int k) {
    return look_back(0, x, k);
}

// float 变参按 double 取出
int vararg_promote_a(int x, int k) {
    return read_double(1, (float)x, k);
}

int vararg_promote_b(int x, int k) {
    return read_double(0, (float)x, k);
}

// 窄整型通过默认实参提升传递
int vararg_small_a(int x, int k) {
    return nth(0, (_Bool)k, (signed char)x);
}

int vararg_small_b(int x, int k) {
    return nth(1, (_Bool)k, (signed char)x);
}
