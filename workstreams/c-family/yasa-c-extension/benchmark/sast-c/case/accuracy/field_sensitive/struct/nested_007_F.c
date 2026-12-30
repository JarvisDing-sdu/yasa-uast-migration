/*
 * evaluation information start
 * real case = false
 * evaluation item = 结构体字段
 * scene introduction = 对照项（嵌套字段写入后，分别读取该字段和外层独立字段）
 * bind_url = accuracy/field_sensitive/struct/nested_007_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
struct Pair { char *data; char *safe; struct { char *v; } inner; };

void nested_007_F(void) {
    struct Pair p;
    p.inner.v = taint_src();
    p.safe = "constant";
    taint_sink(p.safe);
}
