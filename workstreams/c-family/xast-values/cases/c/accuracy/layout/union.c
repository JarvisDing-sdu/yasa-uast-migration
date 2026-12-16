// 准确度->布局与表示->匿名成员与带标签联合

typedef struct {
    int tag;

    union {
        struct {
            int a, b;
        };

        int single;
    };
} Tagged;

typedef union {
    int whole;

    struct {
        unsigned a : 3, b : 3;
    } bits;
} Item;

// 匿名联合嵌套匿名结构体的字段访问
int ce_union_anonymous_a(int x, int k) {
    Tagged obj = {.tag = 1, .a = x, .b = k};
    return obj.b;
}

int ce_union_anonymous_b(int x, int k) {
    Tagged obj = {.tag = 1, .a = x, .b = k};
    return obj.a;
}

// 以标签控制并仅读取当前活动成员
int ce_union_tag_a(int x, int k) {
    Tagged t = {0};
    if (k) {
        t.tag = 1;
        t.a = x;
        t.b = k;
    } else {
        t.single = k;
    }
    return t.tag ? t.b : t.single;
}

int ce_union_tag_b(int x, int k) {
    Tagged t = {0};
    if (k) {
        t.tag = 1;
        t.a = x;
        t.b = k;
    } else {
        t.single = k;
    }
    return t.tag ? t.a : t.single;
}

// 联合成员切换前保留值快照
int ce_union_switch_a(int x, int k) {
    Item s = {.whole = x};
    int saved = s.whole;
    (void)saved;
    s.bits.a = (unsigned)k;
    s.bits.b = 1;
    return (int)(s.bits.a + s.bits.b);
}

int ce_union_switch_b(int x, int k) {
    Item s = {.whole = x};
    int saved = s.whole;
    (void)saved;
    s.bits.a = (unsigned)k;
    s.bits.b = 1;
    return saved + (int)s.bits.a;
}

// 复制含联合的结构体后切换一个对象的成员
int ce_union_copy_a(int x, int k) {
    Tagged s = {.tag = 1, .a = x, .b = k};
    Tagged copy = s;
    copy.single = k;
    copy.tag = 0;
    return s.a + copy.single;
}

int ce_union_copy_b(int x, int k) {
    Tagged s = {.tag = 1, .a = x, .b = k};
    Tagged copy = s;
    copy.single = k;
    copy.tag = 0;
    return s.b + copy.single;
}
