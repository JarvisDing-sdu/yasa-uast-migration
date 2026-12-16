// 准确度->容器与算法->节点提取和容器合并

#include <map>
#include <list>
#include <utility>

// 节点句柄修改键后重新插入
int cx_map_key_a(int x, int k) {
    std::map<int, int> m{{1, x}, {2, k}};
    auto n = m.extract(1);
    n.key() = 3;
    m.insert(std::move(n));
    return m.at(3);
}

int cx_map_key_b(int x, int k) {
    std::map<int, int> m{{1, x}, {2, k}};
    auto n = m.extract(1);
    n.key() = 3;
    m.insert(std::move(n));
    return m.at(2);
}

// 合并时重复键保留在原容器
int cx_map_collision_a(int x, int k) {
    std::map<int, int> a{{1, x}, {2, k}}, b{{1, k}};
    b.merge(a);
    return b.at(1);
}

int cx_map_collision_b(int x, int k) {
    std::map<int, int> a{{1, x}, {2, k}}, b{{1, k}};
    b.merge(a);
    return a.at(1);
}

// 插入失败通过结果对象交还节点
int cx_map_failed_a(int x, int k) {
    std::map<int, int> a{{1, x}}, b{{1, k}};
    auto result = b.insert(a.extract(1));
    return result.position->second;
}

int cx_map_failed_b(int x, int k) {
    std::map<int, int> a{{1, x}}, b{{1, k}};
    auto result = b.insert(a.extract(1));
    return result.node.mapped();
}

// 链表节点移动后原迭代器仍指向该元素
int cx_map_splice_a(int x, int k) {
    std::list<int> a{x, k}, b{k};
    auto it = a.begin();
    b.splice(b.end(), a, it);
    return a.front();
}

int cx_map_splice_b(int x, int k) {
    std::list<int> a{x, k}, b{k};
    auto it = a.begin();
    b.splice(b.end(), a, it);
    return *it;
}
