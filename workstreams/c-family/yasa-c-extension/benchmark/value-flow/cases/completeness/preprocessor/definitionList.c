// 完整度->预处理->重复包含定义清单

#define VF_COMPONENT(name, n) name = n,

enum Channel {

#include "palette.def"
};
#undef VF_COMPONENT
#define VF_COMPONENT(name, n) int name;

typedef struct {
#include "palette.def"
} Channels;

#undef VF_COMPONENT
#define VF_COMPONENT(name, n) [name] = n + 2,
static const int weights[3] = {
#include "palette.def"
};
#undef VF_COMPONENT
#define VF_COMPONENT(name, n)                                                                  \
    case name:                                                                                 \
        return channels.name;

static inline int read_channel(Channels channels, enum Channel c) {
    switch (c) {
#include "palette.def"
    }
    return 0;
}

#undef VF_COMPONENT

// 同一清单生成枚举下标和结构体字段
int def_enum_a(int x, int k) {
    Channels rgb = {x, k, 0};
    return read_channel(rgb, Red);
}

int def_enum_b(int x, int k) {
    Channels rgb = {x, k, 0};
    return read_channel(rgb, Green);
}

// 动态选择由清单生成的 switch 分支
int def_switch_a(int x, int k) {
    Channels rgb = {k, 0, x};
    return read_channel(rgb, (enum Channel)k);
}

int def_switch_b(int x, int k) {
    Channels rgb = {k, 0, x};
    return read_channel(rgb, (enum Channel)(k + 1));
}

// 包含文件展开为数组指定初始化项
int def_initializer_a(int x, int k) {
    int ix = x % 3;
    return weights[k] + (ix < 3);
}

int def_initializer_b(int x, int k) {
    int ix = x % 3;
    return weights[ix] + k;
}

// 重复包含后使用两个不同的命名空间
int def_array_a(int x, int k) {
    Channels rgb = {k, x, k};
    int v[3] = {[Blue] = rgb.Green, [Green] = rgb.Red};
    return v[Blue];
}

int def_array_b(int x, int k) {
    Channels rgb = {k, x, k};
    int v[3] = {[Blue] = rgb.Green, [Green] = rgb.Red};
    return v[Green];
}
