// 准确度->状态与类型->栈展开和异常保持

#include <exception>
#include <optional>
#include <stdexcept>

namespace {
struct OnExit {
    int &value;
    int next;

    ~OnExit() {
        value = next;
    }
};

struct Token {
    int n;
};

inline int recover(std::exception_ptr p, int fallback) {
    try {
        std::rethrow_exception(p);
    } catch (Token t) {
        return t.n;
    } catch (...) {
        return fallback;
    }
}
} // namespace

// 栈展开时析构先于处理器执行
int cx_unwind_scope_a(int x, int k) {
    int n = k;
    try {
        OnExit guard{n, x};
        throw 0;
    } catch (int) {
        return n;
    }
}

int cx_unwind_scope_b(int x, int k) {
    int n = k;
    try {
        OnExit guard{n, x};
        throw 0;
    } catch (int) {
        n = k;
        return n;
    }
}

// exception_ptr 保存并恢复异常值
int cx_unwind_pointer_a(int x, int k) {
    return recover(std::make_exception_ptr(Token{x}), k);
}

int cx_unwind_pointer_b(int x, int k) {
    return recover(std::make_exception_ptr(x), k);
}

// 空可选值触发标准异常的备用分支
int cx_unwind_optional_a(int x, int k) {
    std::optional<int> v = k;
    try {
        return v.value();
    } catch (const std::bad_optional_access &) {
        return x + k;
    }
}

int cx_unwind_optional_b(int x, int k) {
    std::optional<int> v;
    try {
        return v.value();
    } catch (const std::bad_optional_access &) {
        return x + k;
    }
}

// 处理器的值副本与异常引用修改
int cx_unwind_copy_a(int x, int k) {
    try {
        try {
            throw Token{k};
        } catch (Token &t) {
            t.n = x;
            throw;
        }
    } catch (Token t) {
        return t.n;
    }
}

int cx_unwind_copy_b(int x, int k) {
    try {
        try {
            throw Token{k};
        } catch (Token t) {
            t.n = x;
            (void)t;
            throw;
        }
    } catch (Token t) {
        return t.n;
    }
}
