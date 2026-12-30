#include <leveldb/write_batch.h>
#include <leveldb/status.h>
#include <string>

namespace {
struct Sizes final : leveldb::WriteBatch::Handler {
    int keySize = 0, valueSize = 0;

    void Put(const leveldb::Slice &key, const leveldb::Slice &value) override {
        keySize = int(key.size());
        valueSize = int(value.size());
    }

    void Delete(const leveldb::Slice &) override {
    }
};
} // namespace

int observe(int x, int k, int out[4]) {
    std::string a(x + 1, 'a'), b(k + 1, 'b');
    leveldb::Slice s(a);
    s.remove_prefix(1);
    out[0] = int(b.size());
    out[1] = int(s.size());
    leveldb::WriteBatch batch;
    batch.Put(a, b);
    Sizes result;
    if (!batch.Iterate(&result).ok())
        return 1;
    out[2] = result.keySize;
    out[3] = result.valueSize;
    return 0;
}
