// 完整度->布局与表示->尾部可变数组和所有权

#include <stdlib.h>

typedef struct {
    int n;
    int data[];
} Buffer;

static inline Buffer *pair_for(int x, int k) {
    Buffer *p = malloc(sizeof *p + 2 * sizeof(int));
    if (!p)
        abort();
    p->n = 2;
    p->data[0] = x;
    p->data[1] = k;
    return p;
}

static inline void drop(Buffer **p) {
    free(*p);
    *p = NULL;
}

// 柔性数组数据项和独立长度字段
int ce_flex_header_a(int x, int k) {
    Buffer *p = pair_for(x, k);
    int a = p->data[0], n = p->n;
    drop(&p);
    (void)a;
    (void)n;
    return a;
}

int ce_flex_header_b(int x, int k) {
    Buffer *p = pair_for(x, k);
    int a = p->data[0], n = p->n;
    drop(&p);
    (void)a;
    (void)n;
    return n;
}

// 扩容后只访问已初始化的元素
int ce_flex_realloc_a(int x, int k) {
    Buffer *p = pair_for(x, k);
    Buffer *q = realloc(p, sizeof *q + 3 * sizeof(int));
    if (!q)
        abort();
    q->data[2] = k;
    int a = q->data[0], b = q->data[2];
    drop(&q);
    (void)a;
    (void)b;
    return b;
}

int ce_flex_realloc_b(int x, int k) {
    Buffer *p = pair_for(x, k);
    Buffer *q = realloc(p, sizeof *q + 3 * sizeof(int));
    if (!q)
        abort();
    q->data[2] = k;
    int a = q->data[0], b = q->data[2];
    drop(&q);
    (void)a;
    (void)b;
    return a;
}

// 两个独立尾部数组中的同位置元素
int ce_flex_independent_a(int x, int k) {
    Buffer *a = pair_for(x, k), *b = pair_for(k, x);
    int n = a->data[0], m = b->data[0];
    drop(&a);
    drop(&b);
    (void)n;
    (void)m;
    return n;
}

int ce_flex_independent_b(int x, int k) {
    Buffer *a = pair_for(x, k), *b = pair_for(k, x);
    int n = a->data[0], m = b->data[0];
    drop(&a);
    drop(&b);
    (void)n;
    (void)m;
    return m;
}

// 保留数组槽位先前状态再写回
int ce_flex_shift_a(int x, int k) {
    Buffer *p = pair_for(x, k);
    int a = p->data[0];
    p->data[0] = p->data[1];
    int b = p->data[0];
    drop(&p);
    (void)a;
    (void)b;
    return a;
}

int ce_flex_shift_b(int x, int k) {
    Buffer *p = pair_for(x, k);
    int a = p->data[0];
    p->data[0] = p->data[1];
    int b = p->data[0];
    drop(&p);
    (void)a;
    (void)b;
    return b;
}
