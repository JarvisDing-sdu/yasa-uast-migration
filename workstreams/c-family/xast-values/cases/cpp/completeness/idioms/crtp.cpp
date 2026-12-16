// 完整度->现代 C++ 惯用法->静态多态

namespace {
template <class Derived> struct Interface {
    int project(int a, int b) const {
        return static_cast<const Derived &>(*this).pick(a, b);
    }
};

struct A : Interface<A> {
    int pick(int x, int) const {
        return x;
    }
};

struct B : Interface<B> {
    int pick(int, int k) const {
        return k;
    }
};

template <class T> struct Adapter : T {
    int apply(int a, int b) const {
        return this->project(a, b);
    }
};

template <class T> int route(const Interface<T> &op, int a, int b) {
    return op.project(a, b);
}
template <class T> inline constexpr T table{};
} // namespace

// 从模板基类静态转换到具体派生类型
int cx_crtp_project_a(int x, int k) {
    return A{}.project(x, k);
}

int cx_crtp_project_b(int x, int k) {
    return B{}.project(x, k);
}

// 基类模板实参由派生对象推导
int cx_crtp_route_a(int x, int k) {
    return route(B{}, x, k);
}

int cx_crtp_route_b(int x, int k) {
    return route(A{}, x, k);
}

// 多层依赖基类中的名称解析
int cx_crtp_adapter_a(int x, int k) {
    return Adapter<B>{}.apply(x, k);
}

int cx_crtp_adapter_b(int x, int k) {
    return Adapter<A>{}.apply(x, k);
}

// 变量模板存储静态策略对象
int cx_crtp_table_a(int x, int k) {
    return table<B>.project(x, k);
}

int cx_crtp_table_b(int x, int k) {
    return table<A>.project(x, k);
}
