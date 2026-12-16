// 完整度->类型系统->整数转换

#include <limits.h>

// 转为布尔值时非零输入合并
int bool_cast_a(int x, int k) {
    return (_Bool)(x + 1) + k;
}

int bool_cast_b(int x, int k) {
    return (_Bool)x + k;
}

// 窄化为无符号字符时模数回绕
int unsigned_char_a(int x, int k) {
    return (unsigned char)(x + k);
}

int unsigned_char_b(int x, int k) {
    return (unsigned char)((unsigned)x * ((unsigned)UCHAR_MAX + 1u) + (unsigned)k);
}

// 有符号窄整型提升后保留符号
int signed_promote_a(int x, int k) {
    return ((signed char)(x - 4) < 0) + k;
}

int signed_promote_b(int x, int k) {
    return ((signed char)(x - 2) < 0) + k;
}

// 无符号减法以模数运算
int unsigned_wrap_a(int x, int k) {
    return ((unsigned)x - 1u > (unsigned)x) + k;
}

int unsigned_wrap_b(int x, int k) {
    return ((unsigned)x - 1u != (unsigned)x) + k;
}
