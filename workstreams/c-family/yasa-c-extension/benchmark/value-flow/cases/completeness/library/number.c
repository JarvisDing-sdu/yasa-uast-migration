// 完整度->标准库->标准数值接口

#include <stdlib.h>
#include <stdio.h>
#include <ctype.h>

// 十进制解析值和结束位置
int convert_decimal_a(int x, int k) {
    char s[] = "0a";
    s[0] = (char)('0' + x);
    char *end;
    long n = strtol(s, &end, 10);
    (void)n;
    return (int)n + k;
}

int convert_decimal_b(int x, int k) {
    char s[] = "0a";
    s[0] = (char)('0' + x);
    char *end;
    long n = strtol(s, &end, 10);
    (void)n;
    return (int)(end - s) + k;
}

// 标准库 div 的商和余数
int division_pair_a(int x, int k) {
    div_t qr = div(4 * x + k, 4);
    return qr.rem;
}

int division_pair_b(int x, int k) {
    div_t qr = div(4 * x + k, 4);
    return qr.quot;
}

// 字符分类结果与单个数字值
int digit_class_a(int x, int k) {
    int c = '0' + x;
    return (c - '0') + k;
}

int digit_class_b(int x, int k) {
    int c = '0' + x;
    return (isdigit(c) != 0) + k;
}

// 固定宽度输出的长度与末位字符
int decimal_render_a(int x, int k) {
    char text[8];
    int n = snprintf(text, sizeof text, "%02d", x);
    if (n != 2)
        abort();
    return n + k;
}

int decimal_render_b(int x, int k) {
    char text[8];
    int n = snprintf(text, sizeof text, "%02d", x);
    if (n != 2)
        abort();
    return text[1] - '0' + k;
}
