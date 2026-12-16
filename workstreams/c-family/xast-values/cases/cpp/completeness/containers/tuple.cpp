// 完整度->容器与迭代器->tuple 展开和结构转换

#include <tuple>
#include <functional>

namespace {
struct Pair {
    int one, two;
};
} // namespace

// apply 展开为两个函数实参
int cx_tuple_apply_a(int x, int k) {
    auto t = std::make_tuple(x, k);
    return std::apply([](int a, int) { return a; }, t);
}

int cx_tuple_apply_b(int x, int k) {
    auto t = std::make_tuple(x, k);
    return std::apply([](int, int b) { return b; }, t);
}

// tuple_cat 后的位置变化
int cx_tuple_concat_a(int x, int k) {
    auto t = std::tuple_cat(std::tuple{k}, std::tuple{x, k});
    return std::get<1>(t);
}

int cx_tuple_concat_b(int x, int k) {
    auto t = std::tuple_cat(std::tuple{k}, std::tuple{x, k});
    return std::get<2>(t);
}

// make_tuple 自动解开引用包装器
int cx_tuple_ref_a(int x, int k) {
    int a = x;
    auto t = std::make_tuple(a, std::ref(a));
    a = k;
    return std::get<0>(t);
}

int cx_tuple_ref_b(int x, int k) {
    int a = x;
    auto t = std::make_tuple(a, std::ref(a));
    a = k;
    return std::get<1>(t);
}

// make_from_tuple 构造聚合对象
int cx_tuple_construct_a(int x, int k) {
    auto obj = std::make_from_tuple<Pair>(std::tuple{x, k});
    return obj.two;
}

int cx_tuple_construct_b(int x, int k) {
    auto obj = std::make_from_tuple<Pair>(std::tuple{x, k});
    return obj.one;
}
