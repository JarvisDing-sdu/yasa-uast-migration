// 完整度->标准库->字符序列

#include <string.h>

// 终止字符的位置与固定存储长度
int string_length_a(int x, int k) {
    char s[] = "abcd";
    s[x] = '\0';
    return (int)strlen(s) + k;
}

int string_length_b(int x, int k) {
    char s[] = "abcd";
    s[x] = '\0';
    return (int)sizeof s + k;
}

// 仅比较第一个字符或连同第二个字符
int prefix_cmp_a(int x, int k) {
    char a[] = "a0";
    a[1] = (char)('0' + x);
    return (strncmp(a, "a0", 1) == 0) + k;
}

int prefix_cmp_b(int x, int k) {
    char a[] = "a0";
    a[1] = (char)('0' + x);
    return (strncmp(a, "a0", 2) == 0) + k;
}

// 查找字符本身与末尾终止符
int string_char_a(int x, int k) {
    char s[] = "0123";
    const char *found = strchr(s, '0' + x);
    (void)found;
    return (int)(found - s) + k;
}

int string_char_b(int x, int k) {
    char s[] = "0123";
    const char *found = strchr(s, '0' + x);
    (void)found;
    return (int)(strchr(s, '\0') - s) + k;
}

// 前缀匹配仅统计连续允许字符
int string_span_a(int x, int k) {
    char s[] = "000";
    s[0] = (char)('0' + x);
    return (int)strspn(s, "0123") + k;
}

int string_span_b(int x, int k) {
    char s[] = "000";
    s[0] = (char)('0' + x);
    return (int)strspn(s, "01") + k;
}
