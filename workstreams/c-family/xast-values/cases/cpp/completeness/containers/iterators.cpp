// 完整度->容器与迭代器->迭代器适配器

#include <vector>
#include <algorithm>
#include <iterator>
#include <memory>

// 反向迭代器的基准位置
int cx_iter_reverse_a(int x, int k) {
    int v[] = {k, x, k};
    auto r = std::make_reverse_iterator(v + 2);
    return *r;
}

int cx_iter_reverse_b(int x, int k) {
    int v[] = {k, x, k};
    auto r = std::make_reverse_iterator(v + 2);
    return *r.base();
}

// back_inserter 向已有向量末尾复制
int cx_iter_back_a(int x, int k) {
    std::vector<int> out{k};
    int in[] = {x, k};
    std::copy(in, in + 2, std::back_inserter(out));
    return out[1];
}

int cx_iter_back_b(int x, int k) {
    std::vector<int> out{k};
    int in[] = {x, k};
    std::copy(in, in + 2, std::back_inserter(out));
    return out[0];
}

// 迭代器推进和距离计算
int cx_iter_advance_a(int x, int k) {
    int a[] = {k, x, k};
    auto p = a;
    std::advance(p, 1);
    return int(std::distance(a, p));
}

int cx_iter_advance_b(int x, int k) {
    int a[] = {k, x, k};
    auto p = a;
    std::advance(p, 1);
    return *p;
}

// 移动迭代器转移独占指针
int cx_iter_move_a(int x, int k) {
    std::vector<std::unique_ptr<int>> v;
    v.push_back(std::make_unique<int>(x));
    auto it = std::make_move_iterator(v.begin());
    auto obj = *it;
    return v[0] ? *v[0] : k;
}

int cx_iter_move_b(int x, int k) {
    std::vector<std::unique_ptr<int>> v;
    v.push_back(std::make_unique<int>(x));
    auto it = std::make_move_iterator(v.begin());
    auto obj = *it;
    return *obj + k;
}
