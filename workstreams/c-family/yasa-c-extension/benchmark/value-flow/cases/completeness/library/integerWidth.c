// 完整度->标准库->最大宽度整型与格式宏

#include <inttypes.h>
#include <stdlib.h>
#include <stdio.h>

// 最大宽度有符号除法同时输出商余
int wide_div_a(int x, int k) {
    imaxdiv_t result = imaxdiv(8 * k + x, 8);
    return (int)result.quot;
}

int wide_div_b(int x, int k) {
    imaxdiv_t result = imaxdiv(8 * k + x, 8);
    return (int)result.rem;
}

// strtoumax 读取固定长度的二进制文本
int base_number_a(int x, int k) {
    char digits[] = {'1', (char)('0' + (x & 1)), 0};
    char *end;
    uintmax_t n = strtoumax(digits, &end, 2);
    (void)n;
    return (int)n + k;
}

int base_number_b(int x, int k) {
    char digits[] = {'1', (char)('0' + (x & 1)), 0};
    char *end;
    uintmax_t n = strtoumax(digits, &end, 2);
    (void)n;
    return (int)(end - digits) + k;
}

// 拼接 PRIuMAX 宏后提取十位字符
int int_format_a(int x, int k) {
    char buf[8];
    int n = snprintf(buf, sizeof buf, "%" PRIuMAX, (uintmax_t)(10 * (x + 1) + k));
    if (n != 2)
        abort();
    return buf[0] - '0';
}

int int_format_b(int x, int k) {
    char buf[8];
    int n = snprintf(buf, sizeof buf, "%" PRIuMAX, (uintmax_t)(10 * (x + 1) + k));
    if (n != 2)
        abort();
    return buf[1] - '0';
}

// 最大宽度无符号常量与常量掩码
int int_mask_a(int x, int k) {
    uintmax_t bits = UINTMAX_C(1) << (x + 1);
    return (int)(bits & UINTMAX_C(1)) + k;
}

int int_mask_b(int x, int k) {
    uintmax_t bits = UINTMAX_C(1) << (x + 1);
    return (int)(bits & UINTMAX_C(8)) + k;
}
