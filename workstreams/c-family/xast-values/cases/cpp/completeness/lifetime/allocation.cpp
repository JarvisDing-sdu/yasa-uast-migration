// 完整度->对象生命周期->动态对象和显式生存期

#include <memory>
#include <new>
#include <cstddef>

namespace {
struct Cell {
    int value;

    explicit Cell(int v) : value(v) {
    }
};

struct Pool {
    int &record;

    void operator()(Cell *p) const {
        record = p->value;
        delete p;
    }
};
} // namespace

// 标量 new 调用显式构造函数
int cx_new_init_a(int x, int k) {
    Cell *a = new Cell(x);
    [[maybe_unused]] int n = a->value;
    a->value = k;
    [[maybe_unused]] int after = a->value;
    delete a;
    return n;
}

int cx_new_init_b(int x, int k) {
    Cell *a = new Cell(x);
    [[maybe_unused]] int n = a->value;
    a->value = k;
    [[maybe_unused]] int after = a->value;
    delete a;
    return after;
}

// 带元素初始化的数组 new 和 delete[]
int cx_new_array_a(int x, int k) {
    int *p = new int[3]{x, k};
    [[maybe_unused]] int a = p[0], b = p[2];
    delete[] p;
    return b;
}

int cx_new_array_b(int x, int k) {
    int *p = new int[3]{x, k};
    [[maybe_unused]] int a = p[0], b = p[2];
    delete[] p;
    return a;
}

// 定位构造两次并遵守对象生存期
int cx_new_placement_a(int x, int k) {
    alignas(Cell) std::byte place[sizeof(Cell)];
    auto *p = ::new (place) Cell(x);
    std::destroy_at(p);
    p = ::new (place) Cell(k);
    int second = p->value;
    std::destroy_at(p);
    return second;
}

int cx_new_placement_b(int x, int k) {
    alignas(Cell) std::byte place[sizeof(Cell)];
    auto *p = ::new (place) Cell(x);
    int first = p->value;
    std::destroy_at(p);
    p = ::new (place) Cell(k);
    int second = p->value;
    std::destroy_at(p);
    return first + second;
}

// 独占指针自定义删除器回写数值
int cx_new_deleter_a(int x, int k) {
    int dst = k;
    {
        std::unique_ptr<Cell, Pool> p(new Cell(x), Pool{dst});
        p->value = k;
    }
    return dst;
}

int cx_new_deleter_b(int x, int k) {
    int dst = k;
    {
        std::unique_ptr<Cell, Pool> p(new Cell(x), Pool{dst});
    }
    return dst;
}
