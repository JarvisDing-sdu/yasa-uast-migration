// 准确度->对象生命周期->临时对象和返回值

#include <utility>

namespace {
struct Ticket {
    int n;

    Ticket(int value) : n(value) {
    }

    Ticket(const Ticket &) = delete;
    Ticket(Ticket &&) = delete;
};

inline Ticket fresh(int v) {
    return Ticket(v);
}

struct Count {
    int &out;
    int n;

    ~Count() {
        out += n;
    }
};

struct Cell {
    int tag, code;
};
} // namespace

// 不可复制对象的保证复制消除
int cx_temp_elide_a(int x, int k) {
    [[maybe_unused]] auto a = fresh(x);
    [[maybe_unused]] auto b = fresh(k);
    return a.n;
}

int cx_temp_elide_b(int x, int k) {
    [[maybe_unused]] auto a = fresh(x);
    [[maybe_unused]] auto b = fresh(k);
    return b.n;
}

// 常量引用延长聚合临时对象生命周期
int cx_temp_const_a(int x, int k) {
    const Cell &c = Cell{x, k};
    return c.tag;
}

int cx_temp_const_b(int x, int k) {
    const Cell &c = Cell{x, k};
    return c.code;
}

// 直接绑定临时对象的子对象
int cx_temp_sub_a(int x, int k) {
    [[maybe_unused]] const int &a = Cell{x, k}.tag;
    [[maybe_unused]] const int &b = Cell{x, k}.code;
    return a;
}

int cx_temp_sub_b(int x, int k) {
    [[maybe_unused]] const int &a = Cell{x, k}.tag;
    [[maybe_unused]] const int &b = Cell{x, k}.code;
    return b;
}

// 完整表达式结束才销毁临时量
int cx_temp_full_a(int x, int k) {
    int v = k;
    int before = v;
    (void)Count{v, x};
    return before;
}

int cx_temp_full_b(int x, int k) {
    int v = k;
    (void)Count{v, x};
    return v;
}
