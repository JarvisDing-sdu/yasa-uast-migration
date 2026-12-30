// 准确度->组合场景->作用域内提交和回滚

namespace {
struct Save {
    int &current;
    int before;
    bool committed = false;

    explicit Save(int &n) : current(n), before(n) {
    }

    void commit() {
        committed = true;
    }

    ~Save() {
        if (!committed)
            current = before;
    }
};
} // namespace

// 正常离开作用域时选择保留或恢复
int cx_save_commit_a(int x, int k) {
    int a = k;
    {
        Save s(a);
        a = x;
    }
    return a;
}

int cx_save_commit_b(int x, int k) {
    int a = k;
    {
        Save s(a);
        a = x;
        s.commit();
    }
    return a;
}

// 内外两层对象依次恢复旧状态
int cx_save_nested_a(int x, int k) {
    int a = k;
    {
        Save s(a);
        a = x;
        {
            Save t(a);
            a = k;
            t.commit();
        }
        s.commit();
    }
    return a;
}

int cx_save_nested_b(int x, int k) {
    int a = k;
    {
        Save s(a);
        a = x;
        {
            Save t(a);
            a = k;
        }
        s.commit();
    }
    return a;
}

// 抛出异常前改变提交标记
int cx_save_unwind_a(int x, int k) {
    int a = k;
    try {
        Save s(a);
        a = x;
        s.commit();
        throw 0;
    } catch (int) {
    }
    return a;
}

int cx_save_unwind_b(int x, int k) {
    int a = k;
    try {
        Save s(a);
        a = x;
        throw 0;
    } catch (int) {
    }
    return a;
}

// 返回的局部副本先于回滚保存
int cx_save_snapshot_a(int x, int k) {
    int a = k, b = 0;
    {
        Save s(a);
        a = x;
    }
    b = a;
    return b;
}

int cx_save_snapshot_b(int x, int k) {
    int a = k, b = 0;
    {
        Save s(a);
        a = x;
        b = a;
    }
    return b;
}
