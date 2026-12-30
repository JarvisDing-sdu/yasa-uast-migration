// 完整度->容器与迭代器->标准算法与累加器

#include <algorithm>
#include <numeric>
#include <vector>

// transform 回调与写入区间
int cx_algo_transform_a(int x, int k) {
    int in[] = {x, k};
    int out[2] = {};
    std::transform(in, in + 2, out, [](int n) { return n + 1; });
    return out[0];
}

int cx_algo_transform_b(int x, int k) {
    int in[] = {x, k};
    int out[2] = {};
    std::transform(in, in + 2, out, [](int n) { return n + 1; });
    return out[1];
}

// accumulate 的初始值和用户二元操作
int cx_algo_acc_a(int x, int k) {
    int a[] = {x, k};
    return std::accumulate(a, a + 2, 0, [](int, int n) { return n; });
}

int cx_algo_acc_b(int x, int k) {
    int a[] = {x, k};
    return std::accumulate(a, a + 2, 0);
}

// for_each 返回累计状态的函数对象
int cx_algo_for_a(int x, int k) {
    struct Sum {
        int v;

        void operator()(int n) {
            v += n;
        }
    };

    int a[] = {x, k};
    Sum init{0};
    [[maybe_unused]] auto out = std::for_each(a, a + 2, init);
    return out.v;
}

int cx_algo_for_b(int x, int k) {
    struct Sum {
        int v;

        void operator()(int n) {
            v += n;
        }
    };

    int a[] = {x, k};
    Sum init{0};
    [[maybe_unused]] auto out = std::for_each(a, a + 2, init);
    return init.v;
}

// copy_if 选出满足谓词的元素
int cx_algo_partition_a(int x, int k) {
    int a[] = {x, k};
    int out[2] = {};
    [[maybe_unused]] auto end = std::copy_if(a, a + 2, out, [k](int n) { return n > k; });
    return a[1];
}

int cx_algo_partition_b(int x, int k) {
    int a[] = {x, k};
    int out[2] = {};
    [[maybe_unused]] auto end = std::copy_if(a, a + 2, out, [k](int n) { return n > k; });
    return int(end - out);
}
