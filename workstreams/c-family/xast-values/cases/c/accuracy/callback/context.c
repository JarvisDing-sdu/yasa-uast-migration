// 准确度->回调与调用约定->无类型上下文写回

#include "c_api.h"

typedef struct {
    int left, right;
} State;

static inline void put_left(void *data, int n) {
    ((State *)data)->left = n;
}

static inline void put_right(void *data, int n) {
    ((State *)data)->right = n;
}

typedef struct {
    vf_writer writer;
    State *context;
} Event;

static inline void send(Event e, int n) {
    vf_write(e.writer, e.context, n);
}

// 回调跨源文件写回指定字段
int ce_cb_opaque_a(int x, int k) {
    State a = {k, k};
    vf_write(put_left, &a, x);
    return a.right;
}

int ce_cb_opaque_b(int x, int k) {
    State a = {k, k};
    vf_write(put_left, &a, x);
    return a.left;
}

// 相同回调绑定不同上下文实例
int ce_cb_context_a(int x, int k) {
    State a = {k, k}, b = {k, k};
    send((Event){put_right, &a}, x);
    send((Event){put_right, &b}, k);
    return b.right;
}

int ce_cb_context_b(int x, int k) {
    State a = {k, k}, b = {k, k};
    send((Event){put_right, &a}, x);
    send((Event){put_right, &b}, k);
    return a.right;
}

// 不同回调共用同一个无类型上下文
int ce_cb_table_a(int x, int k) {
    State a = {k, k};
    vf_writer ops[] = {put_left, put_right};
    vf_write(ops[k], &a, x);
    return k ? a.left : a.right;
}

int ce_cb_table_b(int x, int k) {
    State a = {k, k};
    vf_writer ops[] = {put_left, put_right};
    vf_write(ops[k], &a, x);
    return k ? a.right : a.left;
}

// 复制事件后替换其中一个回调
int ce_cb_rebind_a(int x, int k) {
    State s = {0};
    Event e = {put_left, &s};
    Event copy = e;
    copy.writer = put_right;
    send(e, x);
    send(copy, k);
    return s.left;
}

int ce_cb_rebind_b(int x, int k) {
    State s = {0};
    Event e = {put_left, &s};
    Event copy = e;
    copy.writer = put_right;
    send(e, x);
    send(copy, k);
    return s.right;
}
