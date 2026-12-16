// 完整度->标准库->宽字符序列

#include <wchar.h>

// 按宽字符统计逻辑长度和物理容量
int wide_count_a(int x, int k) {
    wchar_t text[] = L"xyz";
    text[x] = L'\0';
    return (int)wcslen(text) + k;
}

int wide_count_b(int x, int k) {
    wchar_t text[] = L"xyz";
    text[x] = L'\0';
    return (int)(sizeof text / sizeof *text) + k;
}

// 按元素复制一段宽字符
int wide_copy_a(int x, int k) {
    wchar_t v[] = {L'A' + x, L'B' + k};
    wchar_t out[2];
    wmemcpy(out, v, 2);
    return out[1] - L'B';
}

int wide_copy_b(int x, int k) {
    wchar_t v[] = {L'A' + x, L'B' + k};
    wchar_t out[2];
    wmemcpy(out, v, 2);
    return out[0] - L'A';
}

// 宽字符转换只处理数字前缀
int wide_scan_a(int x, int k) {
    wchar_t text[] = {L'0' + x, L'z', 0};
    wchar_t *end;
    long v = wcstol(text, &end, 10);
    (void)v;
    return (int)v + k;
}

int wide_scan_b(int x, int k) {
    wchar_t text[] = {L'0' + x, L'z', 0};
    wchar_t *end;
    long v = wcstol(text, &end, 10);
    (void)v;
    return (int)(end - text) + k;
}

// 宽字符范围写入的单位为元素
int wide_set_a(int x, int k) {
    wchar_t dst[2] = {L'0' + k, L'0' + k};
    wmemset(dst + 1, L'0' + x, 1);
    return dst[0] - L'0';
}

int wide_set_b(int x, int k) {
    wchar_t dst[2] = {L'0' + k, L'0' + k};
    wmemset(dst + 1, L'0' + x, 1);
    return dst[1] - L'0';
}
