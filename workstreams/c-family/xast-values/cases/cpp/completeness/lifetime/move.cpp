// 完整度->对象生命周期->移动和完美转发

#include <utility>

namespace {
struct Parcel {
    int value;

    explicit Parcel(int n) : value(n) {
    }

    Parcel(Parcel &&p) noexcept : value(std::exchange(p.value, 0)) {
    }

    Parcel &operator=(Parcel &&p) noexcept {
        value = std::exchange(p.value, 1);
        return *this;
    }
};

struct Payload {
    int v, alt;
};

inline int read(const Payload &p) {
    return p.alt;
}

inline int read(Payload &&p) {
    return p.v;
}

template <class T> int forward_read(T &&t) {
    return read(std::forward<T>(t));
}
} // namespace

// 自定义移动构造显式重置源对象
int cx_move_custom_a(int x, int k) {
    Parcel src(x);
    Parcel dst(std::move(src));
    return dst.value + k;
}

int cx_move_custom_b(int x, int k) {
    Parcel src(x);
    Parcel dst(std::move(src));
    return src.value + k;
}

// 移动赋值从旧对象取出并写回固定值
int cx_move_assign_a(int x, int k) {
    Parcel a(x), b(k);
    b = std::move(a);
    return b.value;
}

int cx_move_assign_b(int x, int k) {
    Parcel a(x), b(k);
    b = std::move(a);
    return a.value;
}

// 完美转发选择右值或左值重载
int cx_move_forward_a(int x, int k) {
    Payload p{x, k};
    return forward_read(p);
}

int cx_move_forward_b(int x, int k) {
    Payload p{x, k};
    return forward_read(std::move(p));
}

// exchange 的旧值与目标新值
int cx_move_exchange_a(int x, int k) {
    int v = x;
    [[maybe_unused]] int previous = std::exchange(v, k);
    return previous + v;
}

int cx_move_exchange_b(int x, int k) {
    int v = x;
    [[maybe_unused]] int previous = std::exchange(v, k);
    return v + k;
}
