#ifndef VF_BRIDGE_HPP
#define VF_BRIDGE_HPP

#include "c_api.h"

namespace cross {
struct Row {
    int left;
    int right;
};

struct Data {
    int left;
    int right;
};

int select(int first, int second);
int select(long first, int second);
int scale(int n, int factor = 2);
void reset(Row &dst, int value);
Row transform(Row v);
int via_const_ref(const Row &row);
int local_from_lib(int n, int alt);

inline int local_from_header(int n, int) {
    return n;
}

inline int total = 0;
int replace(int v);

template <class T> T project(const Row &r) {
    return static_cast<T>(r.left);
}

extern template int project<int>(const Row &);

template <class T> int by_tag(T, const Row &r) {
    return r.left;
}

template <> int by_tag<long>(long, const Row &);

struct Choice {
    virtual ~Choice() = default;
    virtual int pick(Row r) const = 0;
};

const Choice &choose(bool first);
int send(const Choice &selector, Row r);

struct Score {
    int value;
    Score(int v);
    Score operator+(Score other) const;
    int get() const;
};

using reader = int (*)(const Row &);
reader select_reader(bool first);

inline int cpp_to_callback(int a, int b) {
    return vf_apply(vf_select_c, a, b);
}
} // namespace cross

extern "C" int vf_first(int a, int b);
extern "C" int vf_second(int a, int b);
extern "C" void vf_left_write(void *data, int value);
#endif
