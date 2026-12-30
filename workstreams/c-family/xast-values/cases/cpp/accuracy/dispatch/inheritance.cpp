// 准确度->名称绑定与分派->多重继承与运行期类型

#include <typeinfo>

namespace {
struct Root {
    int shared = 0;
    virtual ~Root() = default;
};

struct Left : virtual Root {
    int slot = 0;
};

struct Right : virtual Root {
    int slot = 0;
};

struct Both : Left, Right {};

struct Parent {
    int tag;

    explicit Parent(int v) : tag(v) {
    }
};

struct Child : Parent {
    int tag;

    Child(int a, int b) : Parent(a), tag(b) {
    }
};
} // namespace

// 同名字段隐藏和基类限定访问
int cx_inherit_hide_a(int x, int k) {
    Child d{x, k};
    return d.Parent::tag;
}

int cx_inherit_hide_b(int x, int k) {
    Child d{x, k};
    return d.tag;
}

// 菱形继承共享虚基类子对象
int cx_inherit_diamond_a(int x, int k) {
    Both b;
    Left &l = b;
    Right &r = b;
    r.slot = k;
    l.shared = x;
    return r.shared;
}

int cx_inherit_diamond_b(int x, int k) {
    Both b;
    Left &l = b;
    Right &r = b;
    r.slot = k;
    l.shared = x;
    return r.slot;
}

// dynamic_cast 跨基类访问兄弟子对象
int cx_inherit_cross_a(int x, int k) {
    Both b;
    b.Left::slot = x;
    b.Right::slot = k;
    Right *p = &b;
    [[maybe_unused]] auto q = dynamic_cast<Left *>(p);
    return q ? q->slot : k;
}

int cx_inherit_cross_b(int x, int k) {
    Both b;
    b.Left::slot = x;
    b.Right::slot = k;
    Right *p = &b;
    [[maybe_unused]] auto q = dynamic_cast<Left *>(p);
    return p->slot;
}

// typeid 经多态引用取得动态类型
int cx_inherit_type_a(int x, int k) {
    Left a;
    Both b;
    const Root &v = k ? static_cast<const Root &>(b) : static_cast<const Root &>(a);
    return typeid(v) == typeid(Right) ? x : k;
}

int cx_inherit_type_b(int x, int k) {
    Left a;
    Both b;
    const Root &v = k ? static_cast<const Root &>(b) : static_cast<const Root &>(a);
    return typeid(v) == typeid(Both) ? x : k;
}
