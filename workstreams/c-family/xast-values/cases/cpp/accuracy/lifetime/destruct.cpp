// 准确度->对象生命周期->作用域退出和析构副作用

namespace {
struct WriteOnExit {
    int &out;
    int value;

    ~WriteOnExit() {
        out = value;
    }
};

inline int at_return(int a, int b) {
    WriteOnExit w{a, b};
    return a;
}

struct AddOnExit {
    int &out;
    int delta;

    ~AddOnExit() {
        out += delta;
    }
};
} // namespace

// 离开内层块时执行析构写回
int cx_dtor_exit_a(int x, int k) {
    int a = k;
    {
        WriteOnExit w{a, x};
    }
    return a;
}

int cx_dtor_exit_b(int x, int k) {
    int a = k;
    {
        WriteOnExit w{a, x};
    }
    a = k;
    return a;
}

// 同层局部对象按构造逆序析构
int cx_dtor_order_a(int x, int k) {
    int a = 0;
    {
        WriteOnExit first{a, k}, second{a, x};
    }
    return a;
}

int cx_dtor_order_b(int x, int k) {
    int a = 0;
    {
        WriteOnExit first{a, x}, second{a, k};
    }
    return a;
}

// 返回值初始化早于局部析构
int cx_dtor_return_a(int x, int k) {
    return at_return(x, k);
}

int cx_dtor_return_b(int x, int k) {
    return at_return(k, x);
}

// 循环 continue 也触发离开作用域
int cx_dtor_loop_a(int x, int k) {
    int sum = k;
    for (int i = 0; i < 2; ++i) {
        AddOnExit a{sum, x};
        if (!i)
            continue;
        ++sum;
    }
    return sum;
}

int cx_dtor_loop_b(int x, int k) {
    int sum = k;
    for (int i = 0; i < 2; ++i) {
        AddOnExit a{sum, x};
        if (!i)
            continue;
        ++sum;
    }
    sum = k;
    return sum;
}
