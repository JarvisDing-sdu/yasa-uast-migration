// 完整度->预处理与类型选择->多次包含与头文件展开

#define VF_WEIGHT(key, index) V_##key = index,

enum Weight {

#include "weights.inc"
};
#undef VF_WEIGHT
#define VF_WEIGHT(key, index)                                                                  \
    static inline int from_##key(const int a[2]) {                                             \
        return a[index];                                                                       \
    }
#include "weights.inc"
#undef VF_WEIGHT
#define READ_AS(key) from_##key
typedef int (*reader)(const int *);

static inline int call(reader r, const int v[2]) {
    return r(v);
}

// 同一列表头构造枚举索引
int ce_multi_enum_a(int x, int k) {
    int a[2] = {x, k};
    return a[V_second];
}

int ce_multi_enum_b(int x, int k) {
    int a[2] = {x, k};
    return a[V_first];
}

// 列表头的第二次展开生成字段读取器
int ce_multi_access_a(int x, int k) {
    int a[2] = {x, k};
    return from_second(a);
}

int ce_multi_access_b(int x, int k) {
    int a[2] = {x, k};
    return from_first(a);
}

// 标记拼接后形成回调参数
int ce_multi_address_a(int x, int k) {
    int a[2] = {x, k};
    return call(READ_AS(first), a);
}

int ce_multi_address_b(int x, int k) {
    int a[2] = {x, k};
    return call(READ_AS(second), a);
}

// 生成函数构成静态局部回调表
int ce_multi_table_a(int x, int k) {
    int a[2] = {x, k};
    static reader const callbacks[2] = {from_first, from_second};
    return callbacks[V_second](a);
}

int ce_multi_table_b(int x, int k) {
    int a[2] = {x, k};
    static reader const callbacks[2] = {from_first, from_second};
    return callbacks[k](a);
}
