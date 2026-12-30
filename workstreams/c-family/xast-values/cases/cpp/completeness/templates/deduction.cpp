// 完整度->模板与泛型->类模板推导与别名

#include <utility>
#include <type_traits>

namespace {
template <class T> struct Wrap {
    T data;
};
template <class T> Wrap(T &) -> Wrap<T &>;

template <class T> struct Box {
    T value;
    int tag;
};
template <class T> Box(T, int) -> Box<T>;
template <class T> using Ref = Box<T &>;

template <class T> int read(Box<T> b) {
    if constexpr (std::is_reference_v<T>)
        return b.value;
    else
        return b.tag;
}

template <template <class> class C> int project(C<int> v) {
    return v.value;
}
} // namespace

// 显式推导指引产生引用成员
int cx_ctad_reference_a(int x, int k) {
    int a = x;
    [[maybe_unused]] Wrap alias{a};
    [[maybe_unused]] Wrap<int> copy{a};
    a = k;
    return copy.data;
}

int cx_ctad_reference_b(int x, int k) {
    int a = x;
    [[maybe_unused]] Wrap alias{a};
    [[maybe_unused]] Wrap<int> copy{a};
    a = k;
    return alias.data;
}

// 按值推导与显式引用类型区分
int cx_ctad_type_a(int x, int k) {
    [[maybe_unused]] Box val{x, k};
    [[maybe_unused]] Ref<int> alias{x, k};
    return read(val);
}

int cx_ctad_type_b(int x, int k) {
    [[maybe_unused]] Box val{x, k};
    [[maybe_unused]] Ref<int> alias{x, k};
    return read(alias);
}

// 标准 pair 类模板参数推导
int cx_ctad_pair_a(int x, int k) {
    auto p = std::pair{x, k};
    return p.second;
}

int cx_ctad_pair_b(int x, int k) {
    auto p = std::pair{x, k};
    return p.first;
}

// 模板模板形参接收类模板
int cx_ctad_template_a(int x, int k) {
    return project<Box>({x, k});
}

int cx_ctad_template_b(int x, int k) {
    return project<Box>({k, x});
}
