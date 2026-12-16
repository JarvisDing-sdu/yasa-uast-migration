/*
 * evaluation information start
 * real case = false
 * evaluation item = 库函数传播
 * scene introduction = 对照项（追加操作写入最终读取的数组或另一数组）
 * bind_url = completeness/libc_propagation/strcat_002_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
#include <string.h>
void strcat_002_F(void) {
    char buf[64] = "cmd ";
    char other[64] = "cmd ";
    strcat(other, taint_src());
    taint_sink(buf);
}
