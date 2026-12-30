/*
 * evaluation information start
 * real case = false
 * evaluation item = 预处理
 * scene introduction = 对照项（同一宏配置下，比较 switch 内的 case 是否被编译）
 * bind_url = completeness/preprocessor/case_in_ifdef_005_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
void case_in_ifdef_005_F(int n) {
    char *t = taint_src();
    switch (n) {
#ifndef FEATURE
    case 1:
        taint_sink(t);
        break;
#endif
    default:
        break;
    }
}
