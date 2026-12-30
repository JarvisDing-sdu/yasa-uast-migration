/*
 * evaluation information start
 * real case = false
 * evaluation item = 全局变量
 * scene introduction = 对照项（跨函数写入全局量后直接读取，或先重新赋值）
 * bind_url = accuracy/context_sensitive/global_var_011_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
static char *g_value;
static void store(void) { g_value = taint_src(); }
void global_var_011_F(void) {
    store();
    g_value = "constant";
    taint_sink(g_value);
}
