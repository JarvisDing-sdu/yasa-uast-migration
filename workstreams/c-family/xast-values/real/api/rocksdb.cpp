#include <cstdint>
#include <rocksdb/slice.h>
#include <rocksdb/write_batch.h>

int observe(int x, int k, int out[4]) {
    rocksdb::Slice rest("abcd", 4);
    rest.remove_prefix(static_cast<size_t>(3 - x));
    out[0] = static_cast<int>(rest.size());
    out[1] = static_cast<int>(rest.size()) - x + k;
    rocksdb::WriteBatch batch;
    for (int i = 0; i <= k; ++i)
        if (!batch.Put("b", "one").ok())
            return 1;
    batch.SetSavePoint();
    for (int j = 0; j <= x; ++j)
        if (!batch.Put("b", rest).ok())
            return 2;
    out[2] = static_cast<int>(batch.Count());
    if (!batch.RollbackToSavePoint().ok())
        return 3;
    out[3] = static_cast<int>(batch.Count());
    return 0;
}
