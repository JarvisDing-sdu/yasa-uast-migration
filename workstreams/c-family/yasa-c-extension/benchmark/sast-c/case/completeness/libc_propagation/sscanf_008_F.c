/*
 * evaluation information start
 * real case = false
 * evaluation item = 库函数传播
 * scene introduction = 对照项（格式读取后观察写入的数组或独立数组）
 * bind_url = completeness/libc_propagation/sscanf_008_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
#include <stdio.h>
void sscanf_008_F(void) {
    char word[32];
    sscanf(taint_src(), "%31s", word);
    char other[32] = "constant";
    taint_sink(other);
}
