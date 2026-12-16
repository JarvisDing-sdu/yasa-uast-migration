// 准确度->布局与表示->字节重叠和对象表示

#include <string.h>
#include <stdint.h>

// memmove 向右重叠移动按原序列复制
int ce_bytes_right_a(int x, int k) {
    unsigned char a[4] = {(unsigned char)x, (unsigned char)k, 7, 8};
    memmove(a + 1, a, 3);
    return a[2];
}

int ce_bytes_right_b(int x, int k) {
    unsigned char a[4] = {(unsigned char)x, (unsigned char)k, 7, 8};
    memmove(a + 1, a, 3);
    return a[1];
}

// memmove 左移后末尾未写入位置
int ce_bytes_left_a(int x, int k) {
    int a[4] = {k, x, 1, 3};
    memmove(a, a + 1, 3 * sizeof *a);
    return a[3];
}

int ce_bytes_left_b(int x, int k) {
    int a[4] = {k, x, 1, 3};
    memmove(a, a + 1, 3 * sizeof *a);
    return a[0];
}

// 固定宽度对象的字节序无关恢复
int ce_bytes_round_a(int x, int k) {
    uint32_t src[2] = {(uint32_t)x, (uint32_t)k};
    unsigned char bytes[sizeof src];
    uint32_t dst[2] = {0};
    memcpy(bytes, src, sizeof src);
    memcpy(dst, bytes, sizeof dst);
    return (int)dst[0];
}

int ce_bytes_round_b(int x, int k) {
    uint32_t src[2] = {(uint32_t)x, (uint32_t)k};
    unsigned char bytes[sizeof src];
    uint32_t dst[2] = {0};
    memcpy(bytes, src, sizeof src);
    memcpy(dst, bytes, sizeof dst);
    return (int)dst[1];
}

// 部分清空字节数组后读取左右边界
int ce_bytes_clear_a(int x, int k) {
    unsigned char b[4];
    memset(b, x, sizeof b);
    memset(b + 1, k, 2);
    return b[0] + b[3];
}

int ce_bytes_clear_b(int x, int k) {
    unsigned char b[4];
    memset(b, x, sizeof b);
    memset(b + 1, k, 2);
    return b[1] + b[2];
}
