// 完整度->求值与系统接口->标准库输出参数与区域

#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <math.h>

// div 返回结构体中的商和余数
int ce_result_div_a(int x, int k) {
    div_t r = div(4 * k + x, 4);
    return r.quot;
}

int ce_result_div_b(int x, int k) {
    div_t r = div(4 * k + x, 4);
    return r.rem;
}

// modf 拆分精确二进制小数和整数
int ce_result_modf_a(int x, int k) {
    double whole = 0;
    double fraction = modf((double)k + x / 4.0, &whole);
    (void)fraction;
    return (int)whole;
}

int ce_result_modf_b(int x, int k) {
    double whole = 0;
    double fraction = modf((double)k + x / 4.0, &whole);
    (void)fraction;
    return (int)(4 * fraction);
}

// strtol 解析数值和终止游标位置
int ce_result_strtol_a(int x, int k) {
    char s[] = {(char)('0' + x), ':', (char)('0' + k), 0};
    char *end = NULL;
    long n = strtol(s, &end, 10);
    (void)n;
    return (int)(end - s);
}

int ce_result_strtol_b(int x, int k) {
    char s[] = {(char)('0' + x), ':', (char)('0' + k), 0};
    char *end = NULL;
    long n = strtol(s, &end, 10);
    (void)n;
    return (int)n;
}

// 固定格式写入的字符与输出长度
int ce_result_text_a(int x, int k) {
    char s[12];
    int count = snprintf(s, sizeof s, "%d:%d", x, k);
    if (count != 3)
        abort();
    return s[2] - '0';
}

int ce_result_text_b(int x, int k) {
    char s[12];
    int count = snprintf(s, sizeof s, "%d:%d", x, k);
    if (count != 3)
        abort();
    return s[0] - '0';
}
