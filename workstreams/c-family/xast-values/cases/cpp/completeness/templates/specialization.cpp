// 完整度->模板与泛型->显式特化与偏特化

namespace {
template <class T> struct Select {
    static int run(int a, int) {
        return a;
    }
};

template <> struct Select<long> {
    static int run(int, int b) {
        return b;
    }
};

template <class T> struct Select<T *> {
    static int run(int, int b) {
        return b + 1;
    }
};

template <class T> struct Select<const T *> {
    static int run(int a, int) {
        return a + 1;
    }
};

template <class T> int extract(int a, int) {
    return a;
}

template <> inline int extract<unsigned>(int, int b) {
    return b;
}

template <class T = int> struct Record {
    static int pick(int a, int b) {
        return Select<T>::run(a, b);
    }
};
} // namespace

// 类模板主模板与完整特化
int cx_spec_full_a(int x, int k) {
    return Select<long>::run(x, k);
}

int cx_spec_full_b(int x, int k) {
    return Select<int>::run(x, k);
}

// 不同指针形式匹配更具体的偏特化
int cx_spec_partial_a(int x, int k) {
    return Select<const int *>::run(x, k);
}

int cx_spec_partial_b(int x, int k) {
    return Select<int *>::run(x, k);
}

// 函数模板显式特化替换函数体
int cx_spec_function_a(int x, int k) {
    return extract<unsigned>(x, k);
}

int cx_spec_function_b(int x, int k) {
    return extract<int>(x, k);
}

// 默认模板参数经另一层模板转发
int cx_spec_default_a(int x, int k) {
    return Record<long>::pick(x, k);
}

int cx_spec_default_b(int x, int k) {
    return Record<>::pick(x, k);
}
