// 准确度->重载与分派->选择语句首标签前声明

namespace {
int with_prefix(int tag, int a, int b) {
    switch (tag) {
        int cell;
    case 0:
        cell = a;
        return cell;
    default:
        cell = b;
        return cell;
    }
}

int with_init(int tag, int a, int b) {
    switch (const int chosen = tag ? b : a; tag) {
    case 0:
        return chosen;
    default:
        return b;
    }
}

int nested_selection(int tag, int a, int b) {
    int z = b;
    switch (tag) {
    case 0: {
    case 1:
        z = a;
        break;
    }
    default:
        break;
    }
    return z;
}
} // namespace

// 首标签前只做声明并在各分支内完成赋值
int cx_switch_unset_a(int x, int k) {
    return with_prefix(0, x, k);
}

int cx_switch_unset_b(int x, int k) {
    return with_prefix(1, x, k);
}

// switch 初始化语句中的局部量参与选择
int cx_switch_init_a(int x, int k) {
    return with_init(k, x, k);
}

int cx_switch_init_b(int x, int k) {
    return with_init(k + 1, x, k);
}

// 标签进入另一层作用域后的写入
int cx_switch_nested_a(int x, int k) {
    return nested_selection(k, x, k);
}

int cx_switch_nested_b(int x, int k) {
    return nested_selection(k + 2, x, k);
}

// 选择语句内部的同名量离开作用域后失效
int cx_switch_shadow_a(int x, int k) {
    int y = k, z = k;
    switch (int y = x; k) {
    case 0:
        z = y;
        break;
    default:
        z = k;
        break;
    }
    (void)z;
    return y;
}

int cx_switch_shadow_b(int x, int k) {
    int y = k, z = k;
    switch (int y = x; k) {
    case 0:
        z = y;
        break;
    default:
        z = k;
        break;
    }
    (void)z;
    return z + y;
}
