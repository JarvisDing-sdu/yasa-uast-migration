// 完整度->编译单元->三文件调用与内部名称区分

#include "shared.h"

// 跨两个外部函数转发并交换参数
int bridge_chain_a(int x, int k) {
    return vf_bridge_call(2 * x, k);
}

int bridge_chain_b(int x, int k) {
    return vf_bridge_call(2 * k, x);
}

// 中间层从另一个文件返回的记录取值
int bridge_record_a(int x, int k) {
    return vf_bridge_left(x, k);
}

int bridge_record_b(int x, int k) {
    return vf_bridge_left(k, x);
}

// 不同编译单元的同名 static 函数
int bridge_linkage_a(int x, int k) {
    return vf_other_call(x, k);
}

int bridge_linkage_b(int x, int k) {
    return vf_local_call(x, k);
}

// 通过第三个文件写入并从定义处读取外部对象
int bridge_global_a(int x, int k) {
    vf_bridge_write(x);
    return read_shared() + k;
}

int bridge_global_b(int x, int k) {
    vf_bridge_write(x);
    set_external(&vf_shared, k);
    return read_shared();
}
