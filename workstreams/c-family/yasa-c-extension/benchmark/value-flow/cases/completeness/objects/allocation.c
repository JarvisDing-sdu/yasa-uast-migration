// 完整度->对象表示->动态存储

#include <stdlib.h>

static inline int *new_pair(int a, int b) {
    int *p = malloc(2 * sizeof *p);
    if (!p)
        abort();
    p[0] = a;
    p[1] = b;
    return p;
}

// 独立分配的两个对象分别保存数值
int heap_cell_a(int x, int k) {
    int *a = new_pair(x, k), *b = new_pair(k, k);
    int n = b[0];
    free(a);
    free(b);
    return n;
}

int heap_cell_b(int x, int k) {
    int *a = new_pair(x, k), *b = new_pair(k, k);
    int n = a[0];
    free(a);
    free(b);
    return n;
}

// calloc 清零后只写其中一项
int zero_alloc_a(int x, int k) {
    unsigned char *p = calloc(2, 1);
    if (!p)
        abort();
    p[k] = (unsigned char)x;
    int n = p[k];
    free(p);
    return n;
}

int zero_alloc_b(int x, int k) {
    unsigned char *p = calloc(2, 1);
    if (!p)
        abort();
    p[k] = (unsigned char)x;
    int n = p[1 - k];
    free(p);
    return n;
}

// 扩容后保留已有元素并初始化新增元素
int resize_a(int x, int k) {
    int *p = new_pair(k, x);
    int *q = realloc(p, 3 * sizeof *q);
    if (!q) {
        free(p);
        abort();
    }
    q[2] = k;
    int n = q[1];
    free(q);
    return n;
}

int resize_b(int x, int k) {
    int *p = new_pair(k, x);
    int *q = realloc(p, 3 * sizeof *q);
    if (!q) {
        free(p);
        abort();
    }
    q[2] = k;
    int n = q[2];
    free(q);
    return n;
}

// 柔性数组成员与固定长度元数据
int flexible_a(int x, int k) {
    struct Span {
        int n;
        int v[];
    };
    struct Span *p = malloc(sizeof *p + 2 * sizeof(int));
    if (!p)
        abort();
    p->n = 2;
    p->v[k] = x;
    int result = p->n;
    free(p);
    return result;
}

int flexible_b(int x, int k) {
    struct Span {
        int n;
        int v[];
    };
    struct Span *p = malloc(sizeof *p + 2 * sizeof(int));
    if (!p)
        abort();
    p->n = 2;
    p->v[k] = x;
    int result = p->v[k];
    free(p);
    return result;
}
