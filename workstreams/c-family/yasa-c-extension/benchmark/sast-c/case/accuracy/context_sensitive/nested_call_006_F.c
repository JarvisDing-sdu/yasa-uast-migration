/*
 * evaluation information start
 * real case = false
 * evaluation item = 函数调用
 * scene introduction = 对照项（中间层向下转发实参或常量）
 * bind_url = accuracy/context_sensitive/nested_call_006_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
static void level2(char *x) { taint_sink(x); }
static void level1(char *x) { level2("constant"); }
void nested_call_006_F(void) {
    level1(taint_src());
}
