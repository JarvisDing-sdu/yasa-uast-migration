/*
 * evaluation information start
 * real case = false
 * evaluation item = 结构体字段
 * scene introduction = 对照项（被调函数读取同一字段，传入原对象或另一对象地址）
 * bind_url = accuracy/field_sensitive/struct/struct_param_009_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
struct Pair { char *data; char *safe; struct { char *v; } inner; };

static void use(struct Pair *p) {
    taint_sink(p->data);
}
void struct_param_009_F(void) {
    struct Pair p;
    p.data = taint_src();
    struct Pair other = { .data = "constant" };
    use(&other);
}
