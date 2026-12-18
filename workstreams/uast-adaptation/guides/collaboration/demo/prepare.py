"""在两个教学样例旁建立本机专用的编译数据库。只用 Python 标准库。"""
from pathlib import Path
import json
folder=Path(__file__).resolve().parent
commands=[]
for name, driver, standard in [('sample.c','clang','-std=c11'),('sample.cpp','clang++','-std=c++17')]:
    if not (folder/name).is_file():
        raise SystemExit(f'找不到 {name}')
    commands.append(dict(directory=str(folder), file=name, arguments=[driver,standard,'-c',name]))
file=folder/'compile_commands.json'
if file.exists():
    raise SystemExit('编译数据库已存在。脚本不会覆盖已有文件。')
with file.open('x',encoding='utf-8') as out:
    json.dump(commands,out,indent=2,ensure_ascii=False)
print(folder)
