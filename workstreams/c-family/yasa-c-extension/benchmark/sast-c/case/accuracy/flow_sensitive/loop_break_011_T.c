/*
 * evaluation information start
 * real case = true
 * evaluation item = 循环
 * scene introduction = 对照项（退出循环前交换两次赋值的先后顺序）
 * bind_url = accuracy/flow_sensitive/loop_break_011_T
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
void loop_break_011_T(void) {
    char *a = "safe", *b = "safe";
    while (1) {
        b = taint_src();
        a = b;
        break;
    }
    taint_sink(a);
}
