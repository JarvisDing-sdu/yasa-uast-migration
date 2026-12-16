/*
 * evaluation information start
 * real case = false
 * evaluation item = 跨文件
 * scene introduction = 对照项（跨文件传递实参，接收方读取参数或先覆盖它）
 * bind_url = completeness/cross_file/cross_file_call_001_F
 * evaluation information end
 */
char *taint_src(void);
void taint_sink(const char *s);
void consume_other(char *x);
void cross_file_call_001_F(void) {
    consume_other(taint_src());
}
