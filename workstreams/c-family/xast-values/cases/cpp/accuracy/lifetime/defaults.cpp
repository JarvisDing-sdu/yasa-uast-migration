// 准确度->构造与生存期->聚合默认成员的构造和析构

namespace {
struct End {
    int *where;
    int saved;

    ~End() {
        *where = saved;
    }
};

struct Box {
    int *dst;
    int n;
    End reset = End{dst, n};
};

struct Frame {
    Box box;
};
} // namespace

// 省略的默认成员在离开作用域时写回
int cx_dfl_after_a(int x, int k) {
    int result = k, before = k;
    {
        Box b{&result, x};
        before = result;
    }
    (void)before;
    return before;
}

int cx_dfl_after_b(int x, int k) {
    int result = k, before = k;
    {
        Box b{&result, x};
        before = result;
    }
    (void)before;
    return result;
}

// 显式成员初始化取代默认初始化器
int cx_dfl_replace_a(int x, int k) {
    int v = k;
    {
        Box b{&v, x, End{&v, x}};
    }
    return v;
}

int cx_dfl_replace_b(int x, int k) {
    int v = k;
    {
        Box b{&v, x, End{&v, k}};
    }
    return v;
}

// 外层聚合销毁时释放内层默认初始化对象
int cx_dfl_frame_a(int x, int k) {
    int a = k, b = k;
    {
        Frame f{{&a, x}};
    }
    (void)b;
    return b;
}

int cx_dfl_frame_b(int x, int k) {
    int a = k, b = k;
    {
        Frame f{{&a, x}};
    }
    (void)b;
    return a;
}

// 相同目的对象按逆构造顺序更新
int cx_dfl_order_a(int x, int k) {
    int v = 0;
    {
        Box first{&v, x};
        Box second{&v, k};
    }
    return v;
}

int cx_dfl_order_b(int x, int k) {
    int v = 0;
    {
        Box first{&v, k};
        Box second{&v, x};
    }
    return v;
}
