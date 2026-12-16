/*
 * evaluation information start
 * real case = false
 * evaluation item = 结构体字段
 * scene introduction = 对照项（通过结构体指针读取写入字段或独立字段）
 * bind_url = accuracy/field_sensitive/struct/arrow_003_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
struct Pair { char *data; char *safe; struct { char *v; } inner; };

void arrow_003_F(struct Pair *p) {
    p->data = taint_src();
    p->safe = "constant";
    taint_sink(p->safe);
}
