// 准确度->引用与别名->共享所有权和弱引用

#include <memory>

namespace {
struct State {
    int first, second;
};
} // namespace

// 共享指针复制后经副本修改
int cx_shared_copy_a(int x, int k) {
    auto p = std::make_shared<int>(k);
    auto q = p;
    int before = *p;
    *q = x;
    return before + k;
}

int cx_shared_copy_b(int x, int k) {
    auto p = std::make_shared<int>(k);
    auto q = p;
    int before = *p;
    *q = x;
    return *p + before;
}

// 弱引用锁定和对象更新
int cx_shared_weak_a(int x, int k) {
    auto p = std::make_shared<int>(k);
    std::weak_ptr<int> w = p;
    auto old = *p;
    *p = x;
    return *w.lock() + old;
}

int cx_shared_weak_b(int x, int k) {
    auto p = std::make_shared<int>(k);
    std::weak_ptr<int> w = p;
    auto old = *p;
    *p = x;
    return old + k;
}

// 别名构造函数共享控制块且指向不同成员
int cx_shared_alias_a(int x, int k) {
    auto s = std::make_shared<State>(State{x, k});
    std::shared_ptr<int> q(s, &s->second);
    return s->second + *q;
}

int cx_shared_alias_b(int x, int k) {
    auto s = std::make_shared<State>(State{x, k});
    std::shared_ptr<int> q(s, &s->second);
    return s->first + *q;
}

// 释放最后一个所有者后弱引用过期
int cx_shared_expired_a(int x, int k) {
    auto a = std::make_shared<int>(x);
    std::weak_ptr<int> w = a;
    int v = *a;
    a.reset();
    return w.expired() ? k : v;
}

int cx_shared_expired_b(int x, int k) {
    auto a = std::make_shared<int>(x);
    std::weak_ptr<int> w = a;
    int v = *a;
    a.reset();
    return w.expired() ? v : k;
}
