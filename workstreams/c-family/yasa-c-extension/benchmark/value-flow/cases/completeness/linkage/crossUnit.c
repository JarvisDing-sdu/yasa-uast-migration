// 完整度->编译单元->外部链接

#include "shared.h"

// 跨编译单元的算术运算
int external_a(int x, int k) {
    return combine(k, 2 * x);
}

int external_b(int x, int k) {
    return combine(x, 2 * k);
}

// 头文件内联函数
int inline_a(int x, int k) {
    return pick(x, k, k);
}

int inline_b(int x, int k) {
    return pick(x, k, 0);
}

// extern 对象的跨单元读写
int external_slot_a(int x, int k) {
    vf_shared = x;
    return read_shared() + k;
}

int external_slot_b(int x, int k) {
    vf_shared = x;
    vf_shared = k;
    return read_shared();
}

// 跨单元函数经指针写回
int external_ptr_a(int x, int k) {
    int a = k, b = k;
    set_external(&b, x);
    return a;
}

int external_ptr_b(int x, int k) {
    int a = k;
    set_external(&a, x);
    return a;
}
