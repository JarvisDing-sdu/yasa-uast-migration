// 准确度->回调与声明符->数值文本编解码和输出位置

#include <stdlib.h>
#include <stdio.h>

static inline int encode(char buf[static 8], int a, int b) {
    int n = snprintf(buf, 8, "%d:%d", a, b);
    if (n != 3)
        abort();
    return n;
}

// 多输出形参分别接收冒号两侧的数值
int ce_scan_fields_a(int x, int k) {
    char t[8];
    int a = 0, b = 0;
    encode(t, x, k);
    if (sscanf(t, "%d:%d", &a, &b) != 2)
        abort();
    return a;
}

int ce_scan_fields_b(int x, int k) {
    char t[8];
    int a = 0, b = 0;
    encode(t, x, k);
    if (sscanf(t, "%d:%d", &a, &b) != 2)
        abort();
    return b;
}

// 抑制赋值的格式项不消耗输出指针
int ce_scan_skip_a(int x, int k) {
    char t[8];
    int a = 0, b = 0;
    encode(t, x, k);
    if (sscanf(t, "%d:%*d", &a) != 1 || sscanf(t, "%*d:%d", &b) != 1)
        abort();
    return a + b;
}

int ce_scan_skip_b(int x, int k) {
    char t[8];
    int a = 0, b = 0;
    encode(t, x, k);
    if (sscanf(t, "%d:%*d", &a) != 1 || sscanf(t, "%*d:%d", &b) != 1)
        abort();
    return b;
}

// 已读取字符数与读出的整数数值不同
int ce_scan_count_a(int x, int k) {
    char t[8];
    int a = 0, n = 0;
    encode(t, x, k);
    if (sscanf(t, "%d%n", &a, &n) != 1)
        abort();
    return n;
}

int ce_scan_count_b(int x, int k) {
    char t[8];
    int a = 0, n = 0;
    encode(t, x, k);
    if (sscanf(t, "%d%n", &a, &n) != 1)
        abort();
    return a + n;
}

// 数值转换停止指针作为下一次解析的起点
int ce_scan_next_a(int x, int k) {
    char t[8], *end;
    encode(t, x, k);
    int a = (int)strtol(t, &end, 10);
    (void)a;
    int b = (int)strtol(end + 1, NULL, 10);
    return a + b;
}

int ce_scan_next_b(int x, int k) {
    char t[8], *end;
    encode(t, x, k);
    int a = (int)strtol(t, &end, 10);
    (void)a;
    int b = (int)strtol(end + 1, NULL, 10);
    return b;
}
