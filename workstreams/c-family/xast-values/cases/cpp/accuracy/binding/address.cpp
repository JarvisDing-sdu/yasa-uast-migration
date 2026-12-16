// 准确度->引用与别名->重载取址与成员指针

#include <memory>
#include <functional>

namespace {
struct Coord {
    int u;
    int v;

    int read() const {
        return u;
    }

    int other() const {
        return v;
    }
};

struct WithAddress {
    int slot;

    int *operator&() {
        return &slot;
    }
};
} // namespace

// 重载取址与 addressof 得到不同类型
int cx_addr_op_a(int x, int k) {
    WithAddress p{x};
    [[maybe_unused]] int copy = *(&p);
    std::addressof(p)->slot = k;
    return *(&p) + p.slot;
}

int cx_addr_op_b(int x, int k) {
    WithAddress p{x};
    [[maybe_unused]] int copy = *(&p);
    std::addressof(p)->slot = k;
    return copy + p.slot;
}

// 指向成员的数据指针运行期选择
int cx_addr_member_a(int x, int k) {
    Coord p{x, k};
    [[maybe_unused]] int Coord::*m = k ? &Coord::u : &Coord::v;
    return p.*m;
}

int cx_addr_member_b(int x, int k) {
    Coord p{x, k};
    [[maybe_unused]] int Coord::*m = k ? &Coord::u : &Coord::v;
    return p.v;
}

// 指向成员的函数指针和对象指针
int cx_addr_method_a(int x, int k) {
    Coord p{x, k};
    [[maybe_unused]] auto fun = k ? &Coord::read : &Coord::other;
    const Coord *q = &p;
    return (q->*(&Coord::other))();
}

int cx_addr_method_b(int x, int k) {
    Coord p{x, k};
    [[maybe_unused]] auto fun = k ? &Coord::read : &Coord::other;
    const Coord *q = &p;
    return (q->*fun)();
}

// invoke 对成员访问保留引用返回
int cx_addr_invoke_a(int x, int k) {
    Coord s{x, k};
    int &a = std::invoke(&Coord::u, s);
    [[maybe_unused]] int copy = std::invoke(&Coord::u, s);
    a = k;
    return s.u + s.v;
}

int cx_addr_invoke_b(int x, int k) {
    Coord s{x, k};
    int &a = std::invoke(&Coord::u, s);
    [[maybe_unused]] int copy = std::invoke(&Coord::u, s);
    a = k;
    return copy + s.v;
}
