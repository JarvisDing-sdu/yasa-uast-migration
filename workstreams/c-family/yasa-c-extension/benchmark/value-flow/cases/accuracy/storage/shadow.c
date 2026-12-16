// 准确度->存储与作用域->同名变量

static int scope_level;

static inline int get_level(void) {
    return scope_level;
}

// 内层变量与外层变量同名
int block_scope_a(int x, int k) {
    int value = x;
    {
        int value = k;
        (void)value;
    }
    return value;
}

int block_scope_b(int x, int k) {
    int value = k;
    {
        int value = x;
        (void)value;
    }
    return value;
}

// 循环初始化声明的作用域止于循环
int loop_scope_a(int x, int k) {
    int i = x, result = k;
    for (int i = 0; i < 2; ++i)
        result += i;
    (void)result;
    (void)i;
    return result;
}

int loop_scope_b(int x, int k) {
    int i = x, result = k;
    for (int i = 0; i < 2; ++i)
        result += i;
    (void)result;
    (void)i;
    return i;
}

// 局部声明遮蔽文件作用域变量
int file_scope_a(int x, int k) {
    scope_level = x;
    int scope_level = k;
    (void)scope_level;
    return get_level();
}

int file_scope_b(int x, int k) {
    scope_level = x;
    int scope_level = k;
    (void)scope_level;
    return scope_level;
}

// 成员名与局部变量使用不同名字空间
int member_name_a(int x, int k) {
    int value = k;

    struct Data {
        int value;
    } item = {x};

    (void)item;
    (void)value;
    return value;
}

int member_name_b(int x, int k) {
    int value = k;

    struct Data {
        int value;
    } item = {x};

    (void)item;
    (void)value;
    return item.value;
}
