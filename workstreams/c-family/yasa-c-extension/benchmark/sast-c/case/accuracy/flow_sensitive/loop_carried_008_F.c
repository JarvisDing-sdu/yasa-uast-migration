/*
 * evaluation information start
 * real case = false
 * evaluation item = 控制流
 * scene introduction = 对照项（后一轮才读取上一轮写入的值，循环两次或一次）
 * bind_url = accuracy/flow_sensitive/loop_carried_008_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
void loop_carried_008_F(void) {
    char *a = "safe", *b = "safe";
    for (int i = 0; i < 1; i++) {
        a = b;
        b = taint_src();
    }
    taint_sink(a);
}
