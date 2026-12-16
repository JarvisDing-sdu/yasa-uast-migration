// 完整度->回调与调用约定->消费可变参数列表

#include <stdarg.h>

typedef struct {
    int a, b;
} Row;

static inline int read_index(int index, ...) {
    va_list args;
    va_start(args, index);
    int v = 0;
    for (int i = 0; i <= index; ++i)
        v = va_arg(args, int);
    va_end(args);
    return v;
}

static inline int read_record(int index, ...) {
    va_list args;
    va_start(args, index);
    Row v = va_arg(args, Row);
    va_end(args);
    return index ? v.b : v.a;
}

static inline void read_outputs(int a, int b, ...) {
    va_list args;
    va_start(args, b);
    int *left = va_arg(args, int *);
    int *right = va_arg(args, int *);
    *left = a;
    *right = b;
    va_end(args);
}

static inline int consume(va_list *args) {
    return va_arg(*args, int);
}

static inline int use_cursor(int pos, ...) {
    va_list ap;
    va_start(ap, pos);
    int a = consume(&ap);
    int b = consume(&ap);
    va_end(ap);
    return pos ? b : a;
}

// 按索引顺序消费提升后的多个实参
int ce_args_index_a(int x, int k) {
    return read_index(2, k, (short)x, k);
}

int ce_args_index_b(int x, int k) {
    return read_index(1, k, (short)x, k);
}

// 按值穿过省略参数的结构对象
int ce_args_record_a(int x, int k) {
    return read_record(1, (Row){x, k});
}

int ce_args_record_b(int x, int k) {
    return read_record(0, (Row){x, k});
}

// 省略参数携带两个不同写回指针
int ce_args_outputs_a(int x, int k) {
    int a = 0, b = 0;
    read_outputs(x, k, &a, &b);
    (void)a;
    (void)b;
    return b;
}

int ce_args_outputs_b(int x, int k) {
    int a = 0, b = 0;
    read_outputs(x, k, &a, &b);
    (void)a;
    (void)b;
    return a;
}

// 通过 va_list 指针跨函数推进游标
int ce_args_cursor_a(int x, int k) {
    return use_cursor(1, x, k);
}

int ce_args_cursor_b(int x, int k) {
    return use_cursor(0, x, k);
}
