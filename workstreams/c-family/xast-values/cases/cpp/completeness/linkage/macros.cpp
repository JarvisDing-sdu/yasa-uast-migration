// 完整度->跨文件与预处理->模板与预处理器组合

#define VF_BINDING 1
#include "policy.hpp"

namespace {
inline int choose_first(int x, int k) {
    (void)k;
    return VF_PICK(x, k);
}
} // namespace

#undef VF_PICK
#undef VF_BINDING
#define VF_BINDING 0
#include "policy.hpp"

namespace {
inline int choose_second(int x, int k) {
    (void)x;
    return VF_PICK(x, k);
}

#define VF_WEIGHT(key, index)                                                                  \
    inline int get_##key(int a, int b) {                                                       \
        int table[] = {a, b};                                                                  \
        return table[index];                                                                   \
    }
#include "weights.inc"
#undef VF_WEIGHT

template <int I> int at(int a, int b) {
    return I == 0 ? a : b;
}

#define VF_CALL(index, ...) at<index>(__VA_ARGS__)
#define VF_PACK(a, ...) ((a)__VA_OPT__(+(__VA_ARGS__)))
} // namespace

// 两次包含同一策略头按宏选择不同实现
int cx_pp_reinclude_a(int x, int k) {
    return choose_second(x, k);
}

int cx_pp_reinclude_b(int x, int k) {
    return choose_first(x, k);
}

// 宏列表文件生成同族函数
int cx_pp_include_a(int x, int k) {
    return get_first(x, k);
}

int cx_pp_include_b(int x, int k) {
    return get_second(x, k);
}

// 宏展开生成模板实参和调用实参
int cx_pp_template_a(int x, int k) {
    return VF_CALL(0, x, k);
}

int cx_pp_template_b(int x, int k) {
    return VF_CALL(1, x, k);
}

// C++20 可选变参参与算术表达式
int cx_pp_vaopt_a(int x, int k) {
    return VF_PACK(k, x);
}

int cx_pp_vaopt_b(int x, int k) {
    (void)x;
    return VF_PACK(k);
}
