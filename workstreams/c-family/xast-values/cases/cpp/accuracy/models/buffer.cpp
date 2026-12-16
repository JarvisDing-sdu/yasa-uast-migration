// 准确度->组合场景->有界环形容器

#include <array>

namespace {
template <int N> struct Ring {
    std::array<int, N> a{};
    int pos = 0;

    void put(int v) {
        a[pos] = v;
        pos = (pos + 1) % N;
    }

    int recent() const {
        return a[(pos + N - 1) % N];
    }
};
} // namespace

// 覆盖最早位置后仍保留另一元素
int cx_ring_wrap_a(int x, int k) {
    Ring<2> r;
    r.put(0);
    r.put(x);
    r.put(k);
    return r.a[1];
}

int cx_ring_wrap_b(int x, int k) {
    Ring<2> r;
    r.put(0);
    r.put(x);
    r.put(k);
    return r.recent();
}

// 相同下标的前后两次写入
int cx_ring_state_a(int x, int k) {
    Ring<1> r;
    r.put(x);
    [[maybe_unused]] int before = r.recent();
    r.put(k);
    return r.recent();
}

int cx_ring_state_b(int x, int k) {
    Ring<1> r;
    r.put(x);
    [[maybe_unused]] int before = r.recent();
    r.put(k);
    return before;
}

// 复制环形容器的值和写指针
int cx_ring_copy_a(int x, int k) {
    Ring<2> a;
    a.put(x);
    auto b = a;
    b.put(k);
    return a.recent();
}

int cx_ring_copy_b(int x, int k) {
    Ring<2> a;
    a.put(x);
    auto b = a;
    b.put(k);
    return b.recent();
}

// 以输入控制循环次数和下一写入位置
int cx_ring_count_a(int x, int k) {
    Ring<3> a;
    for (int i = 0; i < x; ++i)
        a.put(k);
    return a.pos;
}

int cx_ring_count_b(int x, int k) {
    Ring<3> a;
    for (int i = 0; i < x; ++i)
        a.put(k);
    return a.a[0] - a.a[0] + k;
}
