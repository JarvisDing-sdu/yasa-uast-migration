// 完整度->引用与别名->自定义分解协议和元素次序

#include <tuple>
#include <utility>

namespace {
struct Record {
    int first;
    int last;
};

template <std::size_t I> int &get(Record &r) {
    if constexpr (I == 0)
        return r.last;
    else
        return r.first;
}

template <std::size_t I> int &&get(Record &&r) {
    return std::move(get<I>(r));
}

template <std::size_t I> const int &get(const Record &r) {
    if constexpr (I == 0)
        return r.last;
    else
        return r.first;
}
} // namespace

namespace std {
template <> struct tuple_size<Record> : integral_constant<size_t, 2> {};

template <size_t I> struct tuple_element<I, Record> {
    using type = int;
};
} // namespace std

// 自定义 get 调换结构化绑定可见的成员次序
int cx_tuple_judge_a(int x, int k) {
    Record r{x, k};
    auto [a, b] = r;
    return a;
}

int cx_tuple_judge_b(int x, int k) {
    Record r{x, k};
    auto [a, b] = r;
    return b;
}

// 按引用分解后修改映射的原始字段
int cx_tuple_alias_a(int x, int k) {
    Record r{k, k};
    auto &[a, b] = r;
    a = x;
    return r.first;
}

int cx_tuple_alias_b(int x, int k) {
    Record r{k, k};
    auto &[a, b] = r;
    a = x;
    return r.last;
}

// 只读绑定观察原记录的后续改变
int cx_tuple_const_a(int x, int k) {
    Record r{k, k};
    auto const &[a, b] = r;
    r.first = x;
    return b;
}

int cx_tuple_const_b(int x, int k) {
    Record r{k, k};
    auto const &[a, b] = r;
    r.first = x;
    return a;
}

// 临时对象通过右值分解延长生存期
int cx_tuple_rvalue_a(int x, int k) {
    auto &&[a, b] = Record{k, x};
    return b;
}

int cx_tuple_rvalue_b(int x, int k) {
    auto &&[a, b] = Record{k, x};
    return a;
}
