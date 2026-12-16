/*
 * evaluation information start
 * real case = false
 * evaluation item = 控制流
 * scene introduction = 对照项（while 循环可能进入，或入口条件恒假）
 * bind_url = accuracy/flow_sensitive/while_003_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
void while_003_F(int n) {
    char *t = taint_src();
    while (0) {
        taint_sink(t);
    }
}
