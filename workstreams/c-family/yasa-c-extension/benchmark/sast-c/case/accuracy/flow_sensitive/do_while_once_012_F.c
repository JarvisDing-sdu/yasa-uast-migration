/*
 * evaluation information start
 * real case = false
 * evaluation item = 循环
 * scene introduction = 对照项（常假条件分别放在循环尾和循环头，决定赋值是否执行一次）
 * bind_url = accuracy/flow_sensitive/do_while_once_012_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
void do_while_once_012_F(void) {
    char *a = "safe";
    while (0) {
        a = taint_src();
    }
    taint_sink(a);
}
