/*
 * evaluation information start
 * real case = false
 * evaluation item = 函数指针
 * scene introduction = 对照项（函数指针调用保持相同，目标函数读取实参或常量）
 * bind_url = accuracy/context_sensitive/function_pointer_007_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
static void consume(char *x) { taint_sink("constant"); }
void function_pointer_007_F(void) {
    void (*fp)(char *) = consume;
    fp(taint_src());
}
