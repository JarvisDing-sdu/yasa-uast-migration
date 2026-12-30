// 准确度->运算符与转换->下标和代理对象

namespace {
struct Slots {
    int data[2];

    int &operator[](int i) {
        return data[i];
    }

    int operator[](int i) const {
        return data[1 - i];
    }
};

struct Ptr {
    Slots *p;

    Slots *operator->() const {
        return p;
    }

    Slots &operator*() const {
        return *p;
    }
};

struct Ref {
    int &v;

    operator int() const {
        return v;
    }

    Ref &operator=(int n) {
        v = n;
        return *this;
    }
};

struct Proxy {
    int a, b;

    Ref operator[](int i) {
        return {i ? b : a};
    }
};
} // namespace

// 下标重载返回左值并写入
int cx_op_subscript_a(int x, int k) {
    Slots s{{k, k}};
    s[1] = x;
    return s[0];
}

int cx_op_subscript_b(int x, int k) {
    Slots s{{k, k}};
    s[1] = x;
    return s[1];
}

// 常量对象触发不同下标重载
int cx_op_const_a(int x, int k) {
    Slots s{{x, k}};
    [[maybe_unused]] const Slots &c = s;
    return c[0];
}

int cx_op_const_b(int x, int k) {
    Slots s{{x, k}};
    [[maybe_unused]] const Slots &c = s;
    return s[0];
}

// 箭头与解引用重载指向同一对象
int cx_op_arrow_a(int x, int k) {
    Slots s{{k, k}};
    Ptr p{&s};
    (*p)[k] = x;
    return p->data[k];
}

int cx_op_arrow_b(int x, int k) {
    Slots s{{k, k}};
    Ptr p{&s};
    (*p)[k] = x;
    return p->data[1 - k];
}

// 按值返回的代理持有原成员引用
int cx_op_proxy_a(int x, int k) {
    Proxy p{k, k};
    auto view = p[k];
    view = x;
    return static_cast<int>(p[k]);
}

int cx_op_proxy_b(int x, int k) {
    Proxy p{k, k};
    auto view = p[k];
    view = x;
    return static_cast<int>(p[1 - k]);
}
