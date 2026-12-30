// 准确度->容器与迭代器->向量插入、删除和扩容

#include <vector>

// 在向量中间插入并移动后续元素
int cx_vector_insert_a(int x, int k) {
    std::vector<int> v{k, k};
    v.insert(v.begin() + 1, x);
    return v[2];
}

int cx_vector_insert_b(int x, int k) {
    std::vector<int> v{k, k};
    v.insert(v.begin() + 1, x);
    return v[1];
}

// erase 返回下一个有效迭代器
int cx_vector_erase_a(int x, int k) {
    std::vector<int> v{k, x, k};
    [[maybe_unused]] auto it = v.erase(v.begin());
    return *it;
}

int cx_vector_erase_b(int x, int k) {
    std::vector<int> v{k, x, k};
    [[maybe_unused]] auto it = v.erase(v.begin());
    return v.back();
}

// resize 只为新增位置填充值
int cx_vector_resize_a(int x, int k) {
    std::vector<int> v(2, k);
    v.resize(4, x);
    return v.at(3);
}

int cx_vector_resize_b(int x, int k) {
    std::vector<int> v(2, k);
    v.resize(4, x);
    return v.at(1);
}

// emplace_back 返回新元素引用
int cx_vector_emplace_a(int x, int k) {
    std::vector<int> v{k};
    int &tail = v.emplace_back(k);
    tail = x;
    return v.back();
}

int cx_vector_emplace_b(int x, int k) {
    std::vector<int> v{k};
    int &tail = v.emplace_back(k);
    tail = x;
    return v.front();
}
