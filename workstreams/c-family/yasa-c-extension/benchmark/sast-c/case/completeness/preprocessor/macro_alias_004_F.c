/*
 * evaluation information start
 * real case = false
 * evaluation item = 预处理
 * scene introduction = 对照项（同名无参宏展开为函数调用或字符串常量）
 * bind_url = completeness/preprocessor/macro_alias_004_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
#define READ_INPUT() "constant"
void macro_alias_004_F(void) {
    char *t = READ_INPUT();
    taint_sink(t);
}
