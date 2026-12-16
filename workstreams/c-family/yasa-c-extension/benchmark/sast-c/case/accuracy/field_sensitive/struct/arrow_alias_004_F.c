/*
 * evaluation information start
 * real case = false
 * evaluation item = 结构体字段
 * scene introduction = 对照项（通过指针写字段，比较它指向读取对象或独立对象）
 * bind_url = accuracy/field_sensitive/struct/arrow_alias_004_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
struct Pair { char *data; char *safe; struct { char *v; } inner; };

void arrow_alias_004_F(void) {
    struct Pair p = { .data = "constant" };
    struct Pair other;
    struct Pair *q = &other;
    q->data = taint_src();
    taint_sink(p.data);
}
