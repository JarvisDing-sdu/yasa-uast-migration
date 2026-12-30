// 准确度->现代 C++ 惯用法->共享对象与资源切换

#include <memory>

namespace {
struct Object : std::enable_shared_from_this<Object> {
    int value;

    explicit Object(int n) : value(n) {
    }

    auto view() {
        return shared_from_this();
    }
};

struct Base {
    virtual ~Base() = default;
};

struct Item : Base {
    int n;

    explicit Item(int value) : n(value) {
    }
};

struct Other : Base {
    int n = 0;
};
} // namespace

// shared_from_this 返回同一对象的另一个所有者
int cx_resource_self_a(int x, int k) {
    auto a = std::make_shared<Object>(k);
    auto b = a->view();
    [[maybe_unused]] int old = b->value;
    a->value = x;
    return old;
}

int cx_resource_self_b(int x, int k) {
    auto a = std::make_shared<Object>(k);
    auto b = a->view();
    [[maybe_unused]] int old = b->value;
    a->value = x;
    return b->value;
}

// weak_from_this 在持有者替换后锁定旧对象
int cx_resource_weak_a(int x, int k) {
    auto a = std::make_shared<Object>(x);
    auto w = a->weak_from_this();
    auto keep = a;
    a = std::make_shared<Object>(k);
    return w.lock()->value;
}

int cx_resource_weak_b(int x, int k) {
    auto a = std::make_shared<Object>(x);
    auto w = a->weak_from_this();
    auto keep = a;
    a = std::make_shared<Object>(k);
    return a->value;
}

// 共享指针动态转换可能产生空指针
int cx_resource_cast_a(int x, int k) {
    std::shared_ptr<Base> p = std::make_shared<Item>(x);
    auto a = std::dynamic_pointer_cast<Item>(p);
    auto b = std::dynamic_pointer_cast<Other>(p);
    return b ? b->n : k;
}

int cx_resource_cast_b(int x, int k) {
    std::shared_ptr<Base> p = std::make_shared<Item>(x);
    auto a = std::dynamic_pointer_cast<Item>(p);
    auto b = std::dynamic_pointer_cast<Other>(p);
    return a ? a->n : k;
}

// 独占对象交换所有权后读取
int cx_resource_swap_a(int x, int k) {
    auto a = std::make_unique<int>(x);
    auto b = std::make_unique<int>(k);
    a.swap(b);
    return *b;
}

int cx_resource_swap_b(int x, int k) {
    auto a = std::make_unique<int>(x);
    auto b = std::make_unique<int>(k);
    a.swap(b);
    return *a;
}
