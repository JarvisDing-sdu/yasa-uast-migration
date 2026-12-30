// 完整度->数值与标准库->比较与有序区间

#include <algorithm>
#include <array>
#include <set>

// 稳定排序中相等键保持输入次序
int cx_order_sort_a(int x, int k) {
    struct R {
        int key, n;
    };

    R v[] = {{1, x}, {1, k}};
    std::stable_sort(v, v + 2, [](R a, R b) { return a.key < b.key; });
    return v[0].n;
}

int cx_order_sort_b(int x, int k) {
    struct R {
        int key, n;
    };

    R v[] = {{1, x}, {1, k}};
    std::stable_sort(v, v + 2, [](R a, R b) { return a.key < b.key; });
    return v[1].n;
}

// lower_bound 返回插入位置
int cx_order_lower_a(int x, int k) {
    std::array a{0, 1, 2, 3};
    [[maybe_unused]] auto i = std::lower_bound(a.begin(), a.end(), x);
    return int(a.size()) + k;
}

int cx_order_lower_b(int x, int k) {
    (void)k;
    std::array a{0, 1, 2, 3};
    [[maybe_unused]] auto i = std::lower_bound(a.begin(), a.end(), x);
    return int(i - a.begin());
}

// 有序集合的重复插入和固定元素
int cx_order_set_a(int x, int k) {
    std::set<int> a{k, x};
    return int(a.size());
}

int cx_order_set_b(int x, int k) {
    std::set<int> a{k, x};
    return int(a.contains(k));
}

// equal_range 在已有和缺失键上的跨度
int cx_order_equal_a(int x, int k) {
    int data[] = {0, 1, 1, 2};
    auto r = std::equal_range(data, data + 4, x);
    return int((r.first - data) + (data + 4 - r.first)) + k;
}

int cx_order_equal_b(int x, int k) {
    (void)k;
    int data[] = {0, 1, 1, 2};
    auto r = std::equal_range(data, data + 4, x);
    return int(r.second - r.first);
}
