// 完整度->现代 C++ 惯用法->递归和树结构

#include <memory>

namespace {
struct Node {
    int v;
    std::unique_ptr<Node> child;
};

inline int sum(const Node &root) {
    return root.v + (root.child ? sum(*root.child) : 0);
}

template <int N> int repeat(int n) {
    if constexpr (N == 0)
        return 0;
    else
        return n + repeat<N - 1>(n);
}

inline int odd_step(int n, int x, int k);

inline int even_step(int n, int x, int k) {
    return n ? odd_step(n - 1, x, k) : x;
}

inline int odd_step(int n, int x, int k) {
    return n ? even_step(n - 1, x, k) : k;
}
} // namespace

// 递归累加指针子树和仅读取根节点
int cx_rec_tree_a(int x, int k) {
    Node n{k, std::make_unique<Node>(Node{x, nullptr})};
    return sum(n);
}

int cx_rec_tree_b(int x, int k) {
    Node n{k, std::make_unique<Node>(Node{x, nullptr})};
    return n.v;
}

// 移走子节点后的不同子树
int cx_rec_release_a(int x, int k) {
    Node n{k, std::make_unique<Node>(Node{x, nullptr})};
    auto child = std::move(n.child);
    return sum(*child);
}

int cx_rec_release_b(int x, int k) {
    Node n{k, std::make_unique<Node>(Node{x, nullptr})};
    auto child = std::move(n.child);
    return sum(n);
}

// 以编译期整数为终止条件的模板递归
int cx_rec_template_a(int x, int k) {
    return repeat<3>(x) + k;
}

int cx_rec_template_b(int x, int k) {
    return repeat<0>(x) + k;
}

// 互递归的奇偶深度影响最终选择
int cx_rec_mutual_a(int x, int k) {
    return even_step(3, x, k);
}

int cx_rec_mutual_b(int x, int k) {
    return even_step(2, x, k);
}
