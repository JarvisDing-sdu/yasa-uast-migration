// 完整度->运算符与求值->自定义字面量和常量下标

#include <cstddef>

namespace {
struct Index {
    int i;

    constexpr Index flip() const {
        return Index{1 - i};
    }
};

constexpr Index operator""_idx(unsigned long long i) {
    return Index{int(i % 2)};
}

constexpr Index operator""_len(const char *, std::size_t len) {
    return Index{int(len % 2)};
}

struct Row {
    int a, b;

    int operator[](Index i) const {
        return i.i ? b : a;
    }
};
} // namespace

// 整数后缀转换为重载下标的参数
int cx_lit_suffix_a(int x, int k) {
    Row r{x, k};
    return r[0_idx];
}

int cx_lit_suffix_b(int x, int k) {
    Row r{x, k};
    return r[1_idx];
}

// 用户自定义字符串字面量传递长度
int cx_lit_string_a(int x, int k) {
    Row r{k, x};
    return r["a"_len];
}

int cx_lit_string_b(int x, int k) {
    Row r{k, x};
    return r["ab"_len];
}

// 字面量返回值作为后续成员调用的接收者
int cx_lit_flip_a(int x, int k) {
    Row r{x, k};
    return r[(0_idx).flip()];
}

int cx_lit_flip_b(int x, int k) {
    Row r{x, k};
    return r[(1_idx).flip()];
}

// 条件运算符在字面量对象之间选择
int cx_lit_select_a(int x, int k) {
    Row r{x, k};
    return r[k ? 1_idx : 3_idx];
}

int cx_lit_select_b(int x, int k) {
    Row r{x, k};
    return r[k ? 0_idx : 1_idx];
}
