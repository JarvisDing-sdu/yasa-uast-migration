/*
 * evaluation information start
 * real case = true
 * evaluation item = 库函数长度
 * scene introduction = 对照项（同一初始缓冲区，复制完整短标记或零字节）
 * bind_url = c_semantics/libc/zero_length_memcpy_T
 * evaluation information end
 */
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
char *taint_src(void);
void taint_sink(const char *s);
void zero_length_memcpy_T(void) {
    char buf[64] = "safe";
    memcpy(buf, taint_src(), 16);
    buf[16] = 0;
    taint_sink(buf);
}
