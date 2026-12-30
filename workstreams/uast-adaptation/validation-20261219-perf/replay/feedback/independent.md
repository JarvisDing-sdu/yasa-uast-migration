# 第三批独立项目的首次检查

在运行这五个项目的 UAST 命令前，已固定源码归档（independent.txt）、构建目标（build.sh）、Engine 快照 keyed 和以下源文件契约。只统计编译数据库内 C/C++ 条目。前 17 个项目已参与开发或诊断，不能重复计作新项目。

| 目标 | 源文件 | 对照源码应保留的行为 |
| --- | --- | --- |
| libzip · zip | lib/zip_source_seek.c | zip_source_seek 的 offset、whence 写入局部结构，按地址传入 _zip_source_call，成功后清空 eof 并返回 0。zip_source_seek_compute_offset 在 CUR、END、SET 分别取 offset 加偏移、length 加偏移、直接偏移，各有 break，默认分支报错并返回 -1，末尾返回 new_offset。 |
| Brotli · brotli | c/enc/memory.c | BrotliInitMemoryManager 的两个分支分别存默认和传入的分配、释放函数及上下文。BrotliBootstrapAlloc 按两个函数指针的状态返回 malloc(size)、alloc_func(opaque, size) 或空指针。BrotliBootstrapFree 从结构体读取释放函数和上下文后，以 opaque 和 address 调用。 |
| libzmq · libzmq-static | src/mailbox.cpp | send 的 lock、write(cmd_,false)、flush、unlock 和 !ok 条件触发的 send，接收者分别为锁、管道、信号器。recv 保留两次 read(cmd_)，中间按顺序进入非活动状态、wait(timeout_)、recv_failable 和恢复活动状态。 |
| libebml · ebml | src/EbmlDate.cpp | ReadData 的跳转、读取、解码、字段写回和设置状态必须有序。RenderData 通过 myDate 初始化 b64，向 output.writeFully 传入 b64.endian() 结果的地址和 GetSize()，最终返回 GetSize()。 |
| glslang · glslang | glslang/MachineIndependent/InfoSink.cpp | 第 41、61、81、97 行 append 保留四个不同的定义和符号。分别检查空字符串指针替代文本及 strlen(s)、count 和 c 的顺序、t 直接传递、t.c_str() 传递。 |

按构建数据库逐项核对所有导出，根为 CompileUnit、无语法诊断、未静默回退。契约同时在单文件与批量上验证，另把全部单文件和对应批量树比较。若检查脚本误解节点外形，保留最初的脚本和失败记录，按语言语义查明再修改。若改动转换器，保留本轮原始结果，把触发的项目转入回归集。
