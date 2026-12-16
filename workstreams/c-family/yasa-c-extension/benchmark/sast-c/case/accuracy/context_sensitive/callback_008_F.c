/*
 * evaluation information start
 * real case = false
 * evaluation item = 函数指针
 * scene introduction = 对照项（回调被调用时转发原形参，或传入常量）
 * bind_url = accuracy/context_sensitive/callback_008_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
static void consume(char *x) { taint_sink(x); }
static void apply(void (*cb)(char *), char *arg) { cb("constant"); }
void callback_008_F(void) {
    apply(consume, taint_src());
}
