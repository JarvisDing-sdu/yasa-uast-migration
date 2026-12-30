// 准确度->引用与别名->结构化绑定

#include <tuple>
#include <utility>

namespace {
struct Coords {
    int left;
    int right;
};
} // namespace

// pair 结构化绑定后保留拷贝
int cx_bind_pair_a(int x, int k) {
    std::pair<int, int> p{x, k};
    auto [a, b] = p;
    p.first = b;
    return a + b;
}

int cx_bind_pair_b(int x, int k) {
    std::pair<int, int> p{x, k};
    auto [a, b] = p;
    p.first = b;
    return p.first + b;
}

// 按引用解构数组并写回
int cx_bind_array_a(int x, int k) {
    int raw[2] = {x, k};
    auto &[a, b] = raw;
    a = b;
    b = x;
    return raw[1] + a;
}

int cx_bind_array_b(int x, int k) {
    int raw[2] = {x, k};
    auto &[a, b] = raw;
    a = b;
    b = x;
    return raw[0] + a;
}

// tie 复制赋值与重新排列
int cx_bind_tuple_a(int x, int k) {
    int a = k, b = x;
    std::tie(a, b) = std::make_tuple(b, a);
    return b;
}

int cx_bind_tuple_b(int x, int k) {
    int a = k, b = x;
    std::tie(a, b) = std::make_tuple(b, a);
    return a;
}

// 自定义聚合中的引用成员
int cx_bind_record_a(int x, int k) {
    struct Ref {
        int &alias;
        int saved;
    };

    int y = x;
    auto [a, b] = Ref{y, y};
    a = k;
    return a + y;
}

int cx_bind_record_b(int x, int k) {
    struct Ref {
        int &alias;
        int saved;
    };

    int y = x;
    auto [a, b] = Ref{y, y};
    a = k;
    return b + y;
}
