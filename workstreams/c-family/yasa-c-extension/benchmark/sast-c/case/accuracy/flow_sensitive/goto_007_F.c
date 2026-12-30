/*
 * evaluation information start
 * real case = false
 * evaluation item = 控制流
 * scene introduction = 对照项（条件跳转有路径可达，或条件恒假）
 * bind_url = accuracy/flow_sensitive/goto_007_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
void goto_007_F(int n) {
    char *t = taint_src();
    if (0) goto out;
    return;
out:
    taint_sink(t);
}
