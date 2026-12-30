// 完整度->模板与泛型->实参相关查找与隐藏友元

namespace {
namespace first {
struct Key {
    int v;
};

inline int read(Key k, int) {
    return k.v;
}
} // namespace first

namespace second {
struct Key {
    int v;
};

inline int read(Key, int k) {
    return k;
}
} // namespace second

template <class T> int custom(T t, int k) {
    return read(t, k);
}

struct A {
    int v;

    friend int fetch(A a, int) {
        return a.v;
    }
};

struct B {
    int v;

    friend int fetch(B, int k) {
        return k;
    }
};

template <class T> int hidden(T t, int k) {
    return fetch(t, k);
}

struct Base {
    int select(int n, int) const {
        return n;
    }
};

struct Derived : Base {
    using Base::select;

    int select(long, int n) const {
        return n;
    }
};

namespace preferred {
inline int choose(long, int k) {
    return k;
}
} // namespace preferred

inline namespace current {
inline int choose(int a, int) {
    return a;
}
} // namespace current
} // namespace

// 命名空间通过实参类型参与查找
int cx_lookup_adl_a(int x, int k) {
    return custom(second::Key{x}, k);
}

int cx_lookup_adl_b(int x, int k) {
    return custom(first::Key{x}, k);
}

// 模板实例化时找到隐藏友元
int cx_lookup_friend_a(int x, int k) {
    return hidden(B{x}, k);
}

int cx_lookup_friend_b(int x, int k) {
    return hidden(A{x}, k);
}

// using 恢复基类同名重载
int cx_lookup_using_a(int x, int k) {
    Derived d;
    return d.select(long(x), k);
}

int cx_lookup_using_b(int x, int k) {
    Derived d;
    return d.select(x, k);
}

// 内联命名空间与显式限定候选不同
int cx_lookup_inline_a(int x, int k) {
    return choose(x, k);
}

int cx_lookup_inline_b(int x, int k) {
    return preferred::choose(x, k);
}
