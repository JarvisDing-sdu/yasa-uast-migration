// 完整度->编译单元->跨模块回调与数组归约

#include "shared.h"

static inline int keep_last(int a, int b) {
    (void)a;
    return b;
}

static inline int keep_first(int a, int b) {
    (void)b;
    return a;
}

static inline int add_entry(int value, int bias) {
    return value + bias;
}

// 被调模块回调原模块的本地函数
int send_callback_a(int x, int k) {
    return vf_fold_pair(x, k, keep_last);
}

int send_callback_b(int x, int k) {
    return vf_fold_pair(x, k, keep_first);
}

// 带偏置的回调逐项处理数组
int map_callback_a(int x, int k) {
    int data[] = {k, x, 0};
    return vf_map_sum(data, 3, add_entry, k);
}

int map_callback_b(int x, int k) {
    int data[] = {k, x, 0};
    return vf_map_sum(data, 1, add_entry, k);
}

// 从另一模块取得第三个模块的函数地址
int returned_callback_a(int x, int k) {
    VFMap ops[] = {vf_get_transform(0), vf_get_transform(1)};
    return ops[1](x, k);
}

int returned_callback_b(int x, int k) {
    VFMap ops[] = {vf_get_transform(0), vf_get_transform(1)};
    return ops[0](x, k);
}

// 传回函数指针再用于另一个模块的归约
int indirect_map_a(int x, int k) {
    int values[] = {x, k};
    return vf_map_sum(values, 2, vf_get_transform(0), k);
}

int indirect_map_b(int x, int k) {
    int values[] = {x, k};
    return vf_map_sum(values, 2, vf_get_transform(1), k);
}
