// 准确度->容器与迭代器->有序和无序映射

#include <map>
#include <unordered_map>

// 映射键相邻但对应不同值
int cx_map_keys_a(int x, int k) {
    std::map<int, int> m{{0, x}, {1, k}};
    return m.at(1);
}

int cx_map_keys_b(int x, int k) {
    std::map<int, int> m{{0, x}, {1, k}};
    return m.at(0);
}

// try_emplace 对已有键不覆盖
int cx_map_emplace_a(int x, int k) {
    std::map<int, int> m{{1, k}};
    m.try_emplace(1, x);
    m.try_emplace(2, x);
    return m.at(1);
}

int cx_map_emplace_b(int x, int k) {
    std::map<int, int> m{{1, k}};
    m.try_emplace(1, x);
    m.try_emplace(2, x);
    return m.at(2);
}

// insert_or_assign 改写既有键
int cx_map_assign_a(int x, int k) {
    std::unordered_map<int, int> m{{0, k}, {1, k}};
    auto it = m.insert_or_assign(0, x);
    return it.first->second;
}

int cx_map_assign_b(int x, int k) {
    std::unordered_map<int, int> m{{0, k}, {1, k}};
    auto it = m.insert_or_assign(0, x);
    return int(it.second);
}

// 节点句柄取出并改名后重新插入
int cx_map_extract_a(int x, int k) {
    std::map<int, int> m{{1, x}, {2, k}};
    auto node = m.extract(1);
    node.key() = 3;
    m.insert(std::move(node));
    return m.at(3);
}

int cx_map_extract_b(int x, int k) {
    std::map<int, int> m{{1, x}, {2, k}};
    auto node = m.extract(1);
    node.key() = 3;
    m.insert(std::move(node));
    return m.at(2);
}
