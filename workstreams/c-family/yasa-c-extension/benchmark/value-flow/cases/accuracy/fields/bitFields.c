// 准确度->字段区分->位域和联合体

struct Bits {
    unsigned low : 2;
    unsigned high : 2;
};

union Value {
    int number;
    struct Bits bits;
};

union Tagged {
    struct {
        int kind;
        int number;
    } a;

    struct {
        int kind;
        double value;
    } b;
};

// 相邻无符号位域分别读取
int bit_member_a(int x, int k) {
    struct Bits b = {(unsigned)x, (unsigned)k};
    return (int)b.low;
}

int bit_member_b(int x, int k) {
    struct Bits b = {(unsigned)x, (unsigned)k};
    return (int)b.high;
}

// 二位无符号位域截断高位
int bit_truncate_a(int x, int k) {
    struct Bits b;
    b.low = (unsigned)(x * 4 + k);
    b.high = (unsigned)(x + k);
    return (int)b.low;
}

int bit_truncate_b(int x, int k) {
    struct Bits b;
    b.low = (unsigned)(x * 4 + k);
    b.high = (unsigned)(x + k);
    return (int)b.high;
}

// 联合体活动成员重写后读取最后写入的值
int union_active_a(int x, int k) {
    union Value v = {.number = k};
    v.bits = (struct Bits){(unsigned)x, 0};
    return (int)v.bits.low;
}

int union_active_b(int x, int k) {
    union Value v = {.bits = {(unsigned)x, 0}};
    v.number = k;
    return v.number;
}

// 联合体中两个结构体的公共初始序列
int union_common_a(int x, int k) {
    union Tagged u = {.a = {k, x}};
    return u.b.kind;
}

int union_common_b(int x, int k) {
    union Tagged u = {.a = {k, x}};
    return u.a.number;
}
