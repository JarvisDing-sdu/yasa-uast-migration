/*
 * evaluation information start
 * real case = false
 * evaluation item = 控制流
 * scene introduction = 对照项（do 循环第一次读取之前是否重新赋值）
 * bind_url = accuracy/flow_sensitive/do_while_005_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
void do_while_005_F(int n) {
    char *t = taint_src();
    do {
        t = "constant";
        taint_sink(t);
    } while (--n > 0);
}
