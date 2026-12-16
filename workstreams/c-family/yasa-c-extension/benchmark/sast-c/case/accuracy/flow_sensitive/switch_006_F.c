/*
 * evaluation information start
 * real case = false
 * evaluation item = 控制流
 * scene introduction = 对照项（switch 分支可由参数选中，或常量只选中 default）
 * bind_url = accuracy/flow_sensitive/switch_006_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
void switch_006_F(int n) {
    char *t = taint_src();
    switch (0) {
    case 1:
        taint_sink(t);
        break;
    default:
        break;
    }
}
