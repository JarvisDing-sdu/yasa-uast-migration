// 完整度->编译单元->头文件与内部链接

#include "shared.h"
#include "shared.h"

// 头文件静态对象在两个编译单元各有副本
int private_copy_a(int x, int k) {
    store_private(k);
    write_other(x);
    return load_private();
}

int private_copy_b(int x, int k) {
    store_private(k);
    write_other(x);
    return read_other();
}

// 函数指针作为实参跨编译单元
int header_callback_a(int x, int k) {
    return apply_external(pick, x, k, 1);
}

int header_callback_b(int x, int k) {
    return apply_external(pick, x, k, 0);
}

// 头文件定义结构体并跨文件返回
int extern_record_a(int x, int k) {
    VFPair v = make_external(x, k);
    return v.a;
}

int extern_record_b(int x, int k) {
    VFPair v = make_external(x, k);
    return v.b;
}

// 头文件宏与外部函数组合
int macro_header_a(int x, int k) {
    return VF_COMBINE(k, 2 * x);
}

int macro_header_b(int x, int k) {
    return VF_COMBINE(k, x);
}
