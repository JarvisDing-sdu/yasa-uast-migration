// 完整度->模板与泛型->依赖类型与成员查找

namespace {
struct Left {
    int use(int a, int) const {
        return a;
    }
};

struct Right {
    int use(int, int b) const {
        return b;
    }
};

struct Policy {
    using first = Left;
    using second = Right;
};

template <class P> int via_type(int a, int b) {
    typename P::first v;
    return v.use(a, b);
}

template <class P> struct Reverse {
    using first = typename P::second;
};

struct Picker {
    template <int I> int index(int a, int b) const {
        return I ? b : a;
    }
};

template <int I, class T> int via_member(T obj, int a, int b) {
    return obj.template index<I>(a, b);
}

template <class T> struct Derived : T {
    using T::use;

    int get(int a, int b) const {
        return this->use(a, b);
    }

    int by_using(int a, int b) const {
        return use(a, b);
    }
};
} // namespace

// typename 指定依赖类型后构造对象
int cx_dep_typename_a(int x, int k) {
    return via_type<Reverse<Policy>>(x, k);
}

int cx_dep_typename_b(int x, int k) {
    return via_type<Policy>(x, k);
}

// template 消歧符指定依赖成员模板
int cx_dep_template_a(int x, int k) {
    return via_member<1>(Picker{}, x, k);
}

int cx_dep_template_b(int x, int k) {
    return via_member<0>(Picker{}, x, k);
}

// this 指针查找依赖基类成员
int cx_dep_base_a(int x, int k) {
    return Derived<Right>{}.get(x, k);
}

int cx_dep_base_b(int x, int k) {
    return Derived<Left>{}.get(x, k);
}

// using 引入依赖基类名称
int cx_dep_using_a(int x, int k) {
    return Derived<Right>{}.by_using(x, k);
}

int cx_dep_using_b(int x, int k) {
    return Derived<Left>{}.by_using(x, k);
}
