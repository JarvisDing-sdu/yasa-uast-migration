// 完整度->模板与泛型->显式实例化与成员定义位置

namespace {
template <class T> struct Row {
    T a, b;
    T get() const;
    T other() const;

    static T apply(T x, T y) {
        return x + y;
    }
};

template <class T> T Row<T>::get() const {
    return a;
}
template struct Row<int>;

template <class T> T Row<T>::other() const {
    return b;
}

template int Row<int>::other() const;

template <class T> T first(T a, T) {
    return a;
}

template int first<int>(int, int);

template <class T> T choose(Row<T> a) {
    return a.get();
}

template int choose<int>(Row<int>);
} // namespace

// 类模板的实例化点之前已有成员函数体
int cx_inst_row_a(int x, int k) {
    Row<int> r{x, k};
    return r.get();
}

int cx_inst_row_b(int x, int k) {
    Row<int> r{x, k};
    return r.other();
}

// 独立的函数模板显式实例化保留实参位置
int cx_inst_direct_a(int x, int k) {
    return first<int>(k, x);
}

int cx_inst_direct_b(int x, int k) {
    return first<int>(x, k);
}

// 已实例化类型的静态方法仍按实参计算
int cx_inst_static_a(int x, int k) {
    Row<int> v{x, k};
    return Row<int>::apply(v.a, v.b);
}

int cx_inst_static_b(int x, int k) {
    Row<int> v{x, k};
    return Row<int>::apply(v.b, v.b);
}

// 函数模板接收已实例化的聚合对象
int cx_inst_wrap_a(int x, int k) {
    return choose(Row<int>{x, k});
}

int cx_inst_wrap_b(int x, int k) {
    return choose(Row<int>{k, x});
}
