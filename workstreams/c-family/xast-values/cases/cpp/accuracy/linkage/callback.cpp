// 准确度->跨文件与预处理->C 和 C++ 双向回调

#include "bridge.hpp"

// C 接收 C++ 导出的两种 C 链接回调
int cx_ffi_cb_a(int x, int k) {
    return vf_apply(vf_second, x, k);
}

int cx_ffi_cb_b(int x, int k) {
    return vf_apply(vf_first, x, k);
}

// C 转交无类型上下文给 C++ 回调
int cx_ffi_context_a(int x, int k) {
    cross::Data state{k, k};
    vf_write(vf_left_write, &state, x);
    return state.right;
}

int cx_ffi_context_b(int x, int k) {
    cross::Data state{k, k};
    vf_write(vf_left_write, &state, x);
    return state.left;
}

// 跨语言回调表按控制参数选择
int cx_ffi_dispatch_a(int x, int k) {
    vf_callback callbacks[] = {vf_first, vf_second};
    return vf_apply(callbacks[1], x, k);
}

int cx_ffi_dispatch_b(int x, int k) {
    vf_callback callbacks[] = {vf_first, vf_second};
    return vf_apply(callbacks[k], x, k);
}

// C++ 内联包装器再调用 C 回调
int cx_ffi_roundtrip_a(int x, int k) {
    return cross::cpp_to_callback(k, x);
}

int cx_ffi_roundtrip_b(int x, int k) {
    return cross::cpp_to_callback(x, k);
}
