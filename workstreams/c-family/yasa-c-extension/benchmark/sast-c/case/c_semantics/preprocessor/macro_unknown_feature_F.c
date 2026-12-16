/*
 * evaluation information start
 * real case = false
 * evaluation item = 条件环境
 * scene introduction = 对照项（两题均定义 FEATURE，比较两种相反的编译条件）
 * bind_url = c_semantics/preprocessor/macro_unknown_feature_F
 * evaluation information end
 */
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
char *taint_src(void);
void taint_sink(const char *s);
#ifndef FEATURE
#define INPUT() taint_src()
#else
#define INPUT() "safe"
#endif
void macro_unknown_feature_F(void) { taint_sink(INPUT()); }
