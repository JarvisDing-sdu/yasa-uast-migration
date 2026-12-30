// 准确度->布局与表示->指定初始化和复合字面量

typedef struct {
    int a[3];
    int flag;
} Row;

typedef struct {
    Row rows[2];
    int n;
} Grid;

// 多层成员设计符以及相邻字段隐式补零
int ce_init_designators_a(int x, int k) {
    Grid g = {.rows[1].a[2] = x, .n = k};
    return g.rows[0].a[2] + g.n;
}

int ce_init_designators_b(int x, int k) {
    Grid g = {.rows[1].a[2] = x, .n = k};
    return g.rows[1].a[2] + g.n;
}

// 数组指定初始化后按声明顺序延续
int ce_init_continuation_a(int x, int k) {
    Row r = {.a = {[1] = x, k}, .flag = 1};
    return r.a[2];
}

int ce_init_continuation_b(int x, int k) {
    Row r = {.a = {[1] = x, k}, .flag = 1};
    return r.a[1];
}

// 同块中的两个复合字面量保有独立存储
int ce_init_literal_a(int x, int k) {
    Row *p = &(Row){.flag = x}, *q = &(Row){.flag = k};
    q->a[0] = p->flag;
    return q->flag;
}

int ce_init_literal_b(int x, int k) {
    Row *p = &(Row){.flag = x}, *q = &(Row){.flag = k};
    q->a[0] = p->flag;
    return q->a[0];
}

// 结构赋值整体替换含嵌套数组的对象
int ce_init_record_a(int x, int k) {
    Row a = {.a[1] = x};
    Row b = a;
    (void)b;
    a = (Row){.flag = k};
    return a.a[1] + a.flag;
}

int ce_init_record_b(int x, int k) {
    Row a = {.a[1] = x};
    Row b = a;
    (void)b;
    a = (Row){.flag = k};
    return b.a[1] + a.flag;
}
