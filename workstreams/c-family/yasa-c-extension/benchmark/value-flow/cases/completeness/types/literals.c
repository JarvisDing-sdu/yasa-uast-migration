// 完整度->类型系统->C 字面量和词法连接

#include <uchar.h>
#include <stdint.h>

// 十六进制浮点常量缩放后取整
int hex_float_a(int x, int k) {
    return (int)(0x1p-1 * x) + k;
}

int hex_float_b(int x, int k) {
    return (int)(0x1p-2 * x) + k;
}

// 相邻字符串字面量在翻译期间合并
int adjacent_strings_a(int x, int k) {
    (void)x;
    const char *s = "01"
                    "23";
    return s[k] - '0';
}

int adjacent_strings_b(int x, int k) {
    (void)k;
    const char *s = "01"
                    "23";
    return s[x] - '0';
}

// UTF-16 字面量按码元访问
int utf16_units_a(int x, int k) {
    (void)k;
    const char16_t units[] = u"0123";
    return (int)(units[x] - u'0');
}

int utf16_units_b(int x, int k) {
    (void)x;
    const char16_t units[] = u"0123";
    return (int)(units[k] - u'0');
}

// 八进制整数常量与十进制边界
int octal_digits_a(int x, int k) {
    int n = x + k;
    return n >= 010;
}

int octal_digits_b(int x, int k) {
    int n = x + k;
    return n >= 02;
}
