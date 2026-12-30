// 完整度->名称绑定与分派->成员函数限定符

#include <utility>

namespace {
struct Packet {
    int a, b;

    int read() {
        return a;
    }

    int read() const {
        return b;
    }

    int get() & {
        return a;
    }

    int get() && {
        return b;
    }

    int choose() volatile {
        return a;
    }

    int choose() const volatile {
        return b;
    }
};
} // namespace

// 按对象 const 属性选择成员函数
int cx_method_const_a(int x, int k) {
    Packet p{x, k};
    return p.read();
}

int cx_method_const_b(int x, int k) {
    Packet p{x, k};
    return std::as_const(p).read();
}

// 按对象值类别选择成员函数
int cx_method_ref_a(int x, int k) {
    Packet p{x, k};
    return p.get();
}

int cx_method_ref_b(int x, int k) {
    Packet p{x, k};
    return std::move(p).get();
}

// volatile 对象的限定成员重载
int cx_method_volatile_a(int x, int k) {
    volatile Packet p{x, k};
    [[maybe_unused]] const volatile Packet &q = p;
    return q.choose();
}

int cx_method_volatile_b(int x, int k) {
    volatile Packet p{x, k};
    [[maybe_unused]] const volatile Packet &q = p;
    return p.choose();
}

// 显式消歧后调用重载成员指针
int cx_method_ptr_a(int x, int k) {
    Packet s{x, k};
    [[maybe_unused]] auto read = static_cast<int (Packet::*)()>(&Packet::read);
    [[maybe_unused]] auto checked = static_cast<int (Packet::*)() const>(&Packet::read);
    return (s.*read)();
}

int cx_method_ptr_b(int x, int k) {
    Packet s{x, k};
    [[maybe_unused]] auto read = static_cast<int (Packet::*)()>(&Packet::read);
    [[maybe_unused]] auto checked = static_cast<int (Packet::*)() const>(&Packet::read);
    return (s.*checked)();
}
