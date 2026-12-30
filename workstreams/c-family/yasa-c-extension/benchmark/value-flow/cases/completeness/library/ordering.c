// 完整度->标准库->排序与查找

#include <stdlib.h>

static inline int cmp_int(const void *p, const void *q) {
    int a = *(const int *)p, b = *(const int *)q;
    return (a > b) - (a < b);
}

// 排序固定最大值与随输入变化的最小值
int sort_min_a(int x, int k) {
    int v[] = {x, 5 + k, 4};
    qsort(v, 3, sizeof(int), cmp_int);
    return v[0];
}

int sort_min_b(int x, int k) {
    int v[] = {x, 5 + k, 4};
    qsort(v, 3, sizeof(int), cmp_int);
    return v[2];
}

// 只排序子区间保留外部下标
int sort_span_a(int x, int k) {
    int v[] = {k, 4, x, 7};
    qsort(v + 1, 2, sizeof(int), cmp_int);
    return v[2];
}

int sort_span_b(int x, int k) {
    int v[] = {k, 4, x, 7};
    qsort(v + 1, 2, sizeof(int), cmp_int);
    return v[1];
}

// 二分查找命中与命中值
int binary_search_a(int x, int k) {
    int v[] = {0, 1, 2, 3};
    int *p = bsearch(&x, v, 4, sizeof(int), cmp_int);
    if (!p)
        abort();
    return (p != NULL) + k;
}

int binary_search_b(int x, int k) {
    int v[] = {0, 1, 2, 3};
    int *p = bsearch(&x, v, 4, sizeof(int), cmp_int);
    if (!p)
        abort();
    return *p + k;
}

// 绝对值和固定上界判断
int abs_distance_a(int x, int k) {
    int d = abs(x - k);
    return d;
}

int abs_distance_b(int x, int k) {
    int d = abs(x - k);
    return d < 4;
}
