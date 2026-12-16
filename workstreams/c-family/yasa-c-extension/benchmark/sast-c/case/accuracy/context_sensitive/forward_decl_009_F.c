/*
 * evaluation information start
 * real case = false
 * evaluation item = 函数调用
 * scene introduction = 对照项（先声明后定义，函数体读取参数或常量）
 * bind_url = accuracy/context_sensitive/forward_decl_009_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
static void later(char *x);
void forward_decl_009_F(void) {
    later(taint_src());
}
static void later(char *x) { taint_sink("constant"); }
