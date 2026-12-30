#include "bridge.hpp"

static int local_select(int, int b) {
    return b;
}

extern "C" int vf_select_cpp(int a, int b) {
    return local_select(a, b);
}

extern "C" int vf_first(int a, int) {
    return a;
}

extern "C" int vf_second(int, int b) {
    return b;
}

extern "C" void vf_left_write(void *data, int value) {
    static_cast<cross::Data *>(data)->left = value;
}

namespace cross {
int select(int a, int) {
    return a;
}

int select(long, int b) {
    return b;
}

int scale(int n, int factor) {
    return n * factor;
}

void reset(Row &dst, int value) {
    dst.left = value;
}

Row transform(Row v) {
    return {v.right, v.left};
}

int via_const_ref(const Row &row) {
    return row.right;
}

int local_from_lib(int a, int b) {
    return local_select(a, b);
}

int replace(int v) {
    int old = total;
    total = v;
    return old;
}

template int project<int>(const Row &);

template <> int by_tag<long>(long, const Row &r) {
    return r.right;
}

namespace {
struct First : Choice {
    int pick(Row r) const override {
        return r.left;
    }
};

struct Second : Choice {
    int pick(Row r) const override {
        return r.right;
    }
};

int left(const Row &r) {
    return r.left;
}
} // namespace

const Choice &choose(bool first) {
    static const First a;
    static const Second b;
    if (first)
        return a;
    return b;
}

int send(const Choice &selector, Row r) {
    return selector.pick(r);
}

Score::Score(int v) : value(v) {
}

Score Score::operator+(Score other) const {
    return Score(value + other.value);
}

int Score::get() const {
    return value;
}

reader select_reader(bool first) {
    return first ? left : via_const_ref;
}
} // namespace cross
