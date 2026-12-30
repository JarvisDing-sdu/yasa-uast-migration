/*
 * evaluation information start
 * real case = false
 * evaluation item = 控制流
 * scene introduction = 对照项（输入赋值所在的分支可能执行，或条件恒假）
 * bind_url = accuracy/flow_sensitive/if_else_002_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
void if_else_002_F(int n) {
    char *a;
    if (0) a = taint_src(); else a = "safe";
    taint_sink(a);
}
