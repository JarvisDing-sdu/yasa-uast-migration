/*
 * evaluation information start
 * real case = false
 * evaluation item = 库函数覆盖
 * scene introduction = 对照项（已有固定前缀，追加输入或固定后缀）
 * bind_url = c_semantics/libc/strcat_after_clean_F
 * evaluation information end
 */
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
char *taint_src(void);
void taint_sink(const char *s);
void strcat_after_clean_F(void) {
    char buf[64];
    strcpy(buf, "safe");
    strcat(buf, "constant");
    taint_sink(buf);
}
