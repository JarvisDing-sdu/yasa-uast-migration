// 完整度->标准库->有界块操作

#include <string.h>

// 从数组内偏移处复制单个元素
int copy_element_a(int x, int k) {
    int v[] = {k, x};
    int w[] = {k, k};
    memcpy(w + 1, v + 1, sizeof(int));
    return w[1];
}

int copy_element_b(int x, int k) {
    int v[] = {k, x};
    int w[] = {k, k};
    memcpy(w + 1, v + 1, sizeof(int));
    return w[0];
}

// memmove 向后移动重叠区间
int slide_a(int x, int k) {
    int v[] = {k, x, k};
    memmove(v + 1, v, 2 * sizeof(int));
    return v[1];
}

int slide_b(int x, int k) {
    int v[] = {k, x, k};
    memmove(v + 1, v, 2 * sizeof(int));
    return v[2];
}

// memset 局部清零
int clear_subset_a(int x, int k) {
    unsigned char v[2] = {(unsigned char)x, (unsigned char)x};
    memset(v + k, 0, 1);
    return v[1 - k];
}

int clear_subset_b(int x, int k) {
    unsigned char v[2] = {(unsigned char)x, (unsigned char)x};
    memset(v + k, 0, 1);
    return v[k];
}

// memchr 在已知长度内查找首个相同字节
int first_match_a(int x, int k) {
    unsigned char v[] = {0, (unsigned char)x, 1};
    unsigned char *p = memchr(v, k, sizeof v);
    return p != NULL;
}

int first_match_b(int x, int k) {
    unsigned char v[] = {0, (unsigned char)x, 1};
    unsigned char *p = memchr(v, k, sizeof v);
    return (int)(p - v);
}
