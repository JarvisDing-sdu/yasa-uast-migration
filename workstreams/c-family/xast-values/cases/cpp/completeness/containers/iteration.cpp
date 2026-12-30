// 完整度->容器与迭代器->范围 for 的展开

#include <array>
#include <map>
#include <utility>

namespace {
struct Span {
    int data[2];
};

inline int *begin(Span &s) {
    return s.data;
}

inline int *end(Span &s) {
    return s.data + 2;
}
} // namespace

// 范围 for 的副本与元素引用写入
int cx_iter_copy_a(int x, int k) {
    int a[] = {k, k};
    for (auto &v : a)
        v = x;
    return a[1];
}

int cx_iter_copy_b(int x, int k) {
    int a[] = {k, k};
    for (auto v : a) {
        v = x;
        (void)v;
    }
    return a[1];
}

// 对映射进行结构化绑定遍历
int cx_iter_pair_a(int x, int k) {
    std::map<int, int> m{{1, x}, {2, k}};
    [[maybe_unused]] int keys = 0, values = 0;
    for (const auto &[id, v] : m) {
        keys += id;
        values += v;
    }
    return keys;
}

int cx_iter_pair_b(int x, int k) {
    std::map<int, int> m{{1, x}, {2, k}};
    [[maybe_unused]] int keys = 0, values = 0;
    for (const auto &[id, v] : m) {
        keys += id;
        values += v;
    }
    return values;
}

// 自定义范围由自由 begin 和 end 参与展开
int cx_iter_adl_a(int x, int k) {
    Span s{{x, k}};
    [[maybe_unused]] int sum = 0, n = 0;
    for (int v : s) {
        sum += v;
        ++n;
    }
    return n;
}

int cx_iter_adl_b(int x, int k) {
    Span s{{x, k}};
    [[maybe_unused]] int sum = 0, n = 0;
    for (int v : s) {
        sum += v;
        ++n;
    }
    return sum;
}

// 范围循环直接绑定临时数组对象
int cx_iter_temporary_a(int x, int k) {
    [[maybe_unused]] int last = 0, sum = 0;
    for (int v : std::array{x, k}) {
        last = v;
        sum += v;
    }
    return sum;
}

int cx_iter_temporary_b(int x, int k) {
    [[maybe_unused]] int last = 0, sum = 0;
    for (int v : std::array{x, k}) {
        last = v;
        sum += v;
    }
    return last;
}
