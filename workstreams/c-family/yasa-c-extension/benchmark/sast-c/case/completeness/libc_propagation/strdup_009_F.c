/*
 * evaluation information start
 * real case = false
 * evaluation item = 库函数传播
 * scene introduction = 对照项（复制输入字符串或固定字符串）
 * bind_url = completeness/libc_propagation/strdup_009_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
#include <string.h>
void strdup_009_F(void) {
    taint_sink(strdup("constant"));
}
