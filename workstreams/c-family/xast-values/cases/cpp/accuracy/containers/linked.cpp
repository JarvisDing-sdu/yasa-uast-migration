// 准确度->容器与迭代器->链表、双端队列和栈

#include <list>
#include <forward_list>
#include <deque>
#include <stack>

// splice 将单个节点转交另一个链表
int cx_list_splice_a(int x, int k) {
    std::list<int> a{x, k}, b{k};
    b.splice(b.end(), a, a.begin());
    return b.back();
}

int cx_list_splice_b(int x, int k) {
    std::list<int> a{x, k}, b{k};
    b.splice(b.end(), a, a.begin());
    return a.front();
}

// 单向链表 insert_after 的插入位置
int cx_list_insert_a(int x, int k) {
    std::forward_list<int> v{k};
    [[maybe_unused]] auto it = v.insert_after(v.begin(), x);
    return *it;
}

int cx_list_insert_b(int x, int k) {
    std::forward_list<int> v{k};
    [[maybe_unused]] auto it = v.insert_after(v.begin(), x);
    return v.front();
}

// 双端队列取出头部后追加
int cx_deque_rotate_a(int x, int k) {
    std::deque<int> q{x, k};
    int front = q.front();
    q.pop_front();
    q.push_back(front);
    return q.back();
}

int cx_deque_rotate_b(int x, int k) {
    std::deque<int> q{x, k};
    int front = q.front();
    q.pop_front();
    q.push_back(front);
    return q.front();
}

// 栈顶修改与弹栈前后的状态
int cx_stack_lifo_a(int x, int k) {
    std::stack<int> s;
    s.push(k);
    s.push(x);
    [[maybe_unused]] int top = s.top();
    s.pop();
    return s.top();
}

int cx_stack_lifo_b(int x, int k) {
    std::stack<int> s;
    s.push(k);
    s.push(x);
    [[maybe_unused]] int top = s.top();
    s.pop();
    return top;
}
