// 准确度->状态与类型->变体标签和访问器

#include <variant>

namespace {
struct Width {
    int n;
};

struct Height {
    int n;
};

struct Inspect {
    int operator()(Width w) const {
        return w.n;
    }

    int operator()(Height) const {
        return 3;
    }
};

using Size = std::variant<Width, Height>;
} // namespace

// 按索引区分重复类型的变体
int cx_variant_get_a(int x, int k) {
    std::variant<int, int> v(std::in_place_index<1>, x);
    return int(v.index()) + k;
}

int cx_variant_get_b(int x, int k) {
    std::variant<int, int> v(std::in_place_index<1>, x);
    return std::get<1>(v) + k;
}

// 访问器的重载按当前备选类型选择
int cx_variant_visit_a(int x, int k) {
    Size width = Width{x}, height = Height{x};
    return std::visit(Inspect{}, height) + k;
}

int cx_variant_visit_b(int x, int k) {
    Size width = Width{x}, height = Height{x};
    return std::visit(Inspect{}, width) + k;
}

// get_if 失败时采用固定值
int cx_variant_if_a(int x, int k) {
    Size v = Width{x};
    [[maybe_unused]] auto w = std::get_if<Width>(&v);
    [[maybe_unused]] auto h = std::get_if<Height>(&v);
    return h ? h->n : k;
}

int cx_variant_if_b(int x, int k) {
    Size v = Width{x};
    [[maybe_unused]] auto w = std::get_if<Width>(&v);
    [[maybe_unused]] auto h = std::get_if<Height>(&v);
    return w ? w->n : k;
}

// 变体赋值切换活动成员
int cx_variant_reassign_a(int x, int k) {
    Size v = Width{x};
    [[maybe_unused]] auto original = v;
    v = Height{k};
    return std::get<Height>(v).n;
}

int cx_variant_reassign_b(int x, int k) {
    Size v = Width{x};
    [[maybe_unused]] auto original = v;
    v = Height{k};
    return std::get<Width>(original).n;
}
