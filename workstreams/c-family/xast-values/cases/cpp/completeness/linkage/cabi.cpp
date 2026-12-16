// 完整度->跨文件与预处理->C 接口和 C++ 调用者

#include "bridge.hpp"

// C 函数按值接收结构并返回重排结果
int cx_ffi_record_a(int x, int k) {
    vf_point row{x, k};
    auto out = vf_swap(row);
    return out.second;
}

int cx_ffi_record_b(int x, int k) {
    vf_point row{x, k};
    auto out = vf_swap(row);
    return out.first;
}

// C 函数通过指针写回两个独立输出
int cx_ffi_outputs_a(int x, int k) {
    int l = 0, r = 0;
    vf_split(x, k, &l, &r);
    return l;
}

int cx_ffi_outputs_b(int x, int k) {
    int l = 0, r = 0;
    vf_split(x, k, &l, &r);
    return r;
}

// C 和 C++ 文件的内部同名函数互不覆盖
int cx_ffi_static_a(int x, int k) {
    return vf_select_c(x, k);
}

int cx_ffi_static_b(int x, int k) {
    return vf_select_cpp(x, k);
}

// C 文件内部静态状态跨三次接口调用
int cx_ffi_storage_a(int x, int k) {
    vf_reset_count(k);
    [[maybe_unused]] int before = vf_external_count(x);
    [[maybe_unused]] int after = vf_read_count();
    vf_reset_count(0);
    return before;
}

int cx_ffi_storage_b(int x, int k) {
    vf_reset_count(k);
    [[maybe_unused]] int before = vf_external_count(x);
    [[maybe_unused]] int after = vf_read_count();
    vf_reset_count(0);
    return after;
}
