/*
 * evaluation information start
 * real case = true
 * evaluation item = 编译单元
 * scene introduction = 对照项（两个文件存在同名静态函数，主文件中的函数分别返回输入和常量）
 * bind_url = c_semantics/linkage/static_name_isolated_T
 * evaluation information end
 */
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
char *taint_src(void);
void taint_sink(const char *s);
static char *helper2(void) { return taint_src(); }
void static_name_isolated_T(void) { taint_sink(helper2()); }
