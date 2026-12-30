// 完整度->模板与泛型->非类型参数与编译期分支

#include <array>
#include <type_traits>

namespace {
template <bool B> int field(int a, int b) {
    if constexpr (B)
        return a;
    else
        return b;
}

template <int I> int at(std::array<int, 2> const &values) {
    return std::get<I>(values);
}

struct Tag {
    int index;
};

template <Tag K> int by_object(int x, int k) {
    int data[] = {x, k};
    return data[K.index];
}

struct Row {
    int a, b;
};

template <auto M> int read(const Row &p) {
    return p.*M;
}
} // namespace

// if constexpr 丢弃未选中的分支
int cx_tmpl_if_a(int x, int k) {
    return field<true>(x, k);
}

int cx_tmpl_if_b(int x, int k) {
    return field<false>(x, k);
}

// 非类型实参指定数组位置
int cx_tmpl_index_a(int x, int k) {
    return at<1>({x, k});
}

int cx_tmpl_index_b(int x, int k) {
    return at<0>({x, k});
}

// 结构化类类型作为非类型模板实参
int cx_tmpl_struct_a(int x, int k) {
    return by_object<Tag{0}>(x, k);
}

int cx_tmpl_struct_b(int x, int k) {
    return by_object<Tag{1}>(x, k);
}

// 成员指针作为 auto 非类型模板实参
int cx_tmpl_member_a(int x, int k) {
    return read<&Row::a>({x, k});
}

int cx_tmpl_member_b(int x, int k) {
    return read<&Row::b>({x, k});
}
