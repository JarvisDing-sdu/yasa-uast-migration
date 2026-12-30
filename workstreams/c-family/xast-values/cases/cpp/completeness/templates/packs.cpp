// 完整度->模板与泛型->参数包和折叠表达式

#include <utility>
#include <tuple>

namespace {
template <class... Ts> int total(Ts... v) {
    return (0 + ... + v);
}

template <class... Ts> int last(Ts... v) {
    int z = 0;
    ((z = v), ...);
    return z;
}

template <class... Ts> int apply(int gain, Ts... v) {
    return total((gain * v)...);
}

template <class Tuple, std::size_t... I> int indices(Tuple t, std::index_sequence<I...>) {
    return total(std::get<I>(t)...);
}
} // namespace

// 加法折叠的每个实参和抵消项
int cx_pack_sum_a(int x, int k) {
    return total(1, x, k);
}

int cx_pack_sum_b(int x, int k) {
    return total(x, k, -x);
}

// 逗号折叠只保留最后一次写入
int cx_pack_order_a(int x, int k) {
    return last(1, x, k);
}

int cx_pack_order_b(int x, int k) {
    return last(1, k, x);
}

// 包展开对每一项应用同一倍数
int cx_pack_expand_a(int x, int k) {
    return apply(k, x, k, 1);
}

int cx_pack_expand_b(int x, int k) {
    return apply(0, x, k, 1);
}

// index_sequence 选择元组的子序列
int cx_pack_indices_a(int x, int k) {
    auto t = std::tuple{k, x, 2};
    return indices(t, std::index_sequence<0, 2>{});
}

int cx_pack_indices_b(int x, int k) {
    auto t = std::tuple{k, x, 2};
    return indices(t, std::index_sequence<0, 1>{});
}
