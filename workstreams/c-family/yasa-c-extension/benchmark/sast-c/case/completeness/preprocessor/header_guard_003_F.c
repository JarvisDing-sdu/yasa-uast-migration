/*
 * evaluation information start
 * real case = false
 * evaluation item = 预处理
 * scene introduction = 对照项（头文件保护范围内，读取输入或固定值）
 * bind_url = completeness/preprocessor/header_guard_003_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
#ifndef HEADER_GUARD_003
#define HEADER_GUARD_003
void header_guard_003_F(void) {
    taint_sink("constant");
}
#endif
