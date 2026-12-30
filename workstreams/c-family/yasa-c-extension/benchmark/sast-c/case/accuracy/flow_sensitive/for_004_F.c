/*
 * evaluation information start
 * real case = false
 * evaluation item = 控制流
 * scene introduction = 对照项（相同 for 循环体执行三次或零次）
 * bind_url = accuracy/flow_sensitive/for_004_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
void for_004_F(void) {
    char *t = taint_src();
    for (int i = 0; i < 0; i++) {
        taint_sink(t);
    }
}
