// 完整度->容器与迭代器->C++20 ranges 和视图

#include <ranges>
#include <algorithm>
#include <array>

// 惰性 transform 在迭代时读取更新后的值
int cx_ranges_lazy_a(int x, int k) {
    int a[] = {k, k};
    auto view = a | std::views::transform([](int v) { return v * 2; });
    [[maybe_unused]] int saved = *view.begin();
    a[0] = x;
    return *view.begin();
}

int cx_ranges_lazy_b(int x, int k) {
    int a[] = {k, k};
    auto view = a | std::views::transform([](int v) { return v * 2; });
    [[maybe_unused]] int saved = *view.begin();
    a[0] = x;
    return saved;
}

// 管道串联 drop 和 take
int cx_ranges_drop_a(int x, int k) {
    std::array v{k, x, k};
    auto middle = v | std::views::drop(1) | std::views::take(1);
    return int(std::ranges::distance(middle));
}

int cx_ranges_drop_b(int x, int k) {
    std::array v{k, x, k};
    auto middle = v | std::views::drop(1) | std::views::take(1);
    return *middle.begin();
}

// filter 根据捕获值选择首个元素
int cx_ranges_filter_a(int x, int k) {
    int v[] = {x, k, 4};
    [[maybe_unused]] auto selected = v | std::views::filter([k](int n) { return n > k; });
    return v[1];
}

int cx_ranges_filter_b(int x, int k) {
    int v[] = {x, k, 4};
    [[maybe_unused]] auto selected = v | std::views::filter([k](int n) { return n > k; });
    return *selected.begin();
}

// ranges 算法通过成员指针投影
int cx_ranges_projection_a(int x, int k) {
    struct Row {
        int key, value;
    };

    Row a[] = {{2, x}, {1, k}};
    std::ranges::sort(a, {}, &Row::key);
    return a[1].value;
}

int cx_ranges_projection_b(int x, int k) {
    struct Row {
        int key, value;
    };

    Row a[] = {{2, x}, {1, k}};
    std::ranges::sort(a, {}, &Row::key);
    return a[0].value;
}
